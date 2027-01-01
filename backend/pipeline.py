import logging
from collections.abc import Callable, Iterable
from time import perf_counter

import httpx
import ollama
import requests

from backend.agents.cloud import InvalidAgentResponse
from backend.agents.generator import generate_response, prepare_evidence
from backend.agents.planner import ScopeTooBroad, plan_retrieval
from backend.agents.query import understand_query
from backend.agents.validator import validate_response
from backend.injection.retrieval import execute_retrieval_plan, indexed_catalog
from backend.state import Claim, EvidenceSource, FinalResponse, FinalValidation, PipelineState, ResponseStatus

logger = logging.getLogger(__name__)
MAX_REGENERATIONS = 2


class PipelineProviderError(RuntimeError):
    """A provider could not complete an orchestration stage."""

    def __init__(self, stage: str, *, timed_out: bool = False):
        self.stage = stage
        self.timed_out = timed_out
        super().__init__(f"Inference failed during {stage}")


def timed[**P, T](stage: str, run: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    started = perf_counter()
    try:
        return run(*args, **kwargs)
    except (requests.Timeout, httpx.TimeoutException, TimeoutError) as error:
        raise PipelineProviderError(stage, timed_out=True) from error
    except (requests.RequestException, httpx.HTTPError, ollama.ResponseError, ConnectionError) as error:
        raise PipelineProviderError(stage) from error
    finally:
        logger.info("stage=%s elapsed_ms=%.0f", stage, (perf_counter() - started) * 1000)


def result(
    status: ResponseStatus,
    answer: str = "",
    *,
    claims: Iterable[Claim] = (),
    sources: Iterable[EvidenceSource] = (),
    limitations: Iterable[str] = (),
    validation: FinalValidation | None = None,
) -> FinalResponse:
    return {
        "status": status, "answer": answer, "claims": list(claims), "sources": list(sources),
        "limitations": list(limitations), "validation": validation,
    }


def run_pipeline(question: str) -> PipelineState:
    """Coordinate a request and retain its intermediate state in local memory."""
    state: PipelineState = {"original_query": question, "retry_count": 0}
    state["final_response"] = _answer(state)
    return state


def answer_question(question: str) -> FinalResponse:
    """Return the public response used by Flask and command-line callers."""
    return run_pipeline(question)["final_response"]


def _answer(state: PipelineState) -> FinalResponse:
    question = state["original_query"]
    try:
        understanding = timed("understanding", understand_query, question)
    except InvalidAgentResponse as error:
        raise PipelineProviderError("understanding") from error
    state["understanding"] = understanding
    if understanding["status"] == "clarification_required":
        return result("clarification_required", "Which company, role, year, or interview topic do you mean?")
    if understanding["status"] == "unsupported":
        return result("unsupported", "Ask a question about internship or placement interview experiences.")
    try:
        years = timed("catalog", indexed_catalog)["year"]
        plan = timed("planning", plan_retrieval, question, understanding, years)
    except ScopeTooBroad as error:
        return result("clarification_required", str(error))
    except InvalidAgentResponse as error:
        raise PipelineProviderError("planning") from error

    state["retrieval_plan"] = plan
    retrieval = timed("retrieval", execute_retrieval_plan, plan)
    state["retrieved_documents"] = retrieval
    sources, coverage = prepare_evidence(retrieval)
    if not sources:
        message = (
            "The requested relative period falls outside the indexed years."
            if plan.get("outside_period") else
            "No interview evidence matched the requested filters."
        )
        return result("insufficient_evidence", message)

    limitations = ["These are candidate-reported experiences. Folder years identify dataset groups."]
    for group in coverage:
        if not group["source_ids"]:
            label = " / ".join(group[key] for key in ("company", "year", "role") if group[key])
            limitations.append(f"No evidence was retrieved for {label or 'one requested group'}.")
    if understanding["requires_prediction"]:
        limitations.append("Historical reports cannot establish what a future round will include.")

    feedback = None
    best = []
    best_score = (0, 0)
    complete = False
    for retry_count in range(MAX_REGENERATIONS + 1):
        state["retry_count"] = retry_count
        state.pop("generated_answer", None)
        state.pop("validation_results", None)
        attempt = retry_count + 1
        try:
            claims = timed("generation", generate_response, question, sources, coverage, feedback)
            state["generated_answer"] = claims
            report = timed("validation", validate_response, question, claims, sources, coverage)
            state["validation_results"] = report
            accepted = [claims[index - 1] for index in report["supported_claims"]]
            cited = {identity for claim in accepted for identity in claim["source_ids"]}
            score = (sum(not cited.isdisjoint(group["source_ids"]) for group in coverage), len(accepted))
            logger.info("review attempt=%s accepted=%s total=%s complete=%s",
                        attempt, len(accepted), len(claims), report["passed"])
            if report["passed"]:
                best, complete = accepted, True
                break
            if score > best_score:
                best, best_score = accepted, score
            feedback = {
                "rejected_claims": [
                    claim["text"][:160] for index, claim in enumerate(claims, 1)
                    if index not in report["supported_claims"]
                ],
                "missing_information": [issue[:160] for issue in report["missing_information"][:3]],
                "instruction": "Use only direct support from the cited excerpts.",
            }
        except InvalidAgentResponse:
            feedback = {"response_format": "Use the requested structure and existing source IDs."}
            logger.info("review attempt=%s invalid_format=true", attempt)
    if best:
        cited = {identity for claim in best for identity in claim["source_ids"]}
        partial = not complete
        for group in coverage:
            ids = group["source_ids"]
            if ids and cited.isdisjoint(ids):
                label = " / ".join(group[key] for key in ("company", "year", "role") if group[key])
                limitations.append(f"No supported answer was produced for {label or 'one requested group'}.")
                partial = True
            elif not ids:
                partial = True
        if not complete:
            limitations.append("The evidence check verified only part of the requested answer.")
        return result(
            "answered", "\n\n".join(claim["text"] for claim in best), claims=best,
            sources=[source for source in sources if source["id"] in cited],
            limitations=limitations,
            validation={"passed": True, "attempts": attempt, "partial": partial},
        )
    return result(
        "insufficient_evidence", "I could not verify an answer from the retrieved interview reports.",
        limitations=limitations, validation={"passed": False, "attempts": attempt},
    )
