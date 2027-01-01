import json

import ollama

from backend.agents.cloud import InvalidAgentResponse
from backend.config import OLLAMA_CONTEXT, OLLAMA_MODEL, OLLAMA_PORT, OLLAMA_TIMEOUT
from backend.state import EvidenceCoverage, EvidenceSource

client = ollama.Client(
    host=f"http://127.0.0.1:{OLLAMA_PORT}",
    timeout=OLLAMA_TIMEOUT,
    trust_env=False,
    follow_redirects=False,
)


def local_json(system, payload, *, schema, max_tokens=700):
    response = client.chat(
        model=OLLAMA_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False, separators=(",", ":"))},
        ],
        format=schema,
        think=False,
        options={"temperature": 0.0, "num_ctx": OLLAMA_CONTEXT, "num_predict": max_tokens},
        keep_alive="2m",
    )
    try:
        result = json.loads(response["message"]["content"])
    except (KeyError, ValueError, TypeError) as error:
        raise InvalidAgentResponse("Invalid local JSON") from error
    if not isinstance(result, dict):
        raise InvalidAgentResponse("Expected a local JSON object")
    return result


def evidence_payload(question: str, sources: list[EvidenceSource], coverage: list[EvidenceCoverage]):
    return {
        "question": question,
        "evidence": [{key: value for key, value in source.items() if key != "source"} for source in sources],
        "coverage": coverage,
    }
