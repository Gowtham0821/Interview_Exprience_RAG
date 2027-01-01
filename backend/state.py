"""Data contracts shared by the agents, retrieval, and orchestration."""

from typing import Literal, NotRequired, TypedDict


class ReadyQuery(TypedDict):
    status: Literal["ready"]
    intent: str
    companies: list[str]
    years: list[str]
    roles: list[str]
    topics: list[str]
    comparison_dimensions: list[str]
    relative_period: str | None
    requires_prediction: bool


class DeferredQuery(TypedDict):
    status: Literal["clarification_required", "unsupported"]


type QueryUnderstanding = ReadyQuery | DeferredQuery


class Filters(TypedDict):
    company: str | None
    year: str | None
    role: str | None


class RetrievalTask(Filters):
    topics: list[str]
    search_query: str
    top_k: int


class RetrievalPlan(TypedDict):
    retrieval_tasks: list[RetrievalTask]
    outside_period: NotRequired[bool]


class SourceMetadata(TypedDict, total=False):
    company: str | None
    year: str | None
    role: str | None
    source: str | None
    page_number: int | str | None


class RetrievedChunk(TypedDict):
    id: str
    text: str
    metadata: SourceMetadata
    distance: float


class RetrievalGroup(RetrievalTask):
    chunks: list[RetrievedChunk]


class RetrievalResults(TypedDict):
    retrieval_results: list[RetrievalGroup]


class EvidenceSource(SourceMetadata):
    id: str
    excerpt: str


class EvidenceCoverage(Filters):
    source_ids: list[str]


class Claim(TypedDict):
    text: str
    source_ids: list[str]


class ValidationReport(TypedDict):
    passed: bool
    addresses_question: bool
    supported_claims: list[int]
    unsupported_claims: list[int]
    contradictions: list[int]
    irrelevant_claims: list[int]
    missing_information: list[str]


class FinalValidation(TypedDict):
    passed: bool
    attempts: int
    partial: NotRequired[bool]


type ResponseStatus = Literal["answered", "clarification_required", "unsupported", "insufficient_evidence"]


class FinalResponse(TypedDict):
    status: ResponseStatus
    answer: str
    claims: list[Claim]
    sources: list[EvidenceSource]
    limitations: list[str]
    validation: FinalValidation | None


class PipelineState(TypedDict):
    """Local request state. Only final_response is returned by the API."""

    original_query: str
    retry_count: int
    understanding: NotRequired[QueryUnderstanding]
    retrieval_plan: NotRequired[RetrievalPlan]
    retrieved_documents: NotRequired[RetrievalResults]
    generated_answer: NotRequired[list[Claim]]
    validation_results: NotRequired[ValidationReport]
    final_response: NotRequired[FinalResponse]
