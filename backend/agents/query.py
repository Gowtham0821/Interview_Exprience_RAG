import re

from backend.agents.cloud import InvalidAgentResponse, complete
from backend.state import QueryUnderstanding, ReadyQuery

INTENTS = {
    "factual", "company_summary", "comparison", "year_analysis", "topic_analysis",
    "preparation_guidance", "process_analysis", "dataset_overview",
}
ARRAY_FIELDS = ("companies", "years", "roles", "topics", "comparison_dimensions")
QUERY_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["intent", "status", "relative_period", "requires_prediction", *ARRAY_FIELDS],
    "properties": {
        "intent": {"type": "string", "enum": sorted(INTENTS)},
        "status": {"type": "string", "enum": ["ready", "clarification_required", "unsupported"]},
        "relative_period": {"type": ["string", "null"]},
        "requires_prediction": {"type": "boolean"},
        **{field: {"type": "array", "items": {"type": "string"}} for field in ARRAY_FIELDS},
    },
}
SYSTEM_PROMPT = """
Classify a student question about historical internship or placement interviews.
Return a JSON object with intent (factual, company_summary, comparison, year_analysis,
topic_analysis, preparation_guidance, process_analysis, dataset_overview), companies,
years, roles, topics (arrays of strings), comparison_dimensions (array of company,
year, role or topic), relative_period (null or last_N_years), requires_prediction
(boolean) and status (ready, clarification_required, unsupported).
Extract only filters the student specified. General topics such as software
development or coding are not role filters. Absent years must be an empty array.
For an inclusive year range, list each calendar year in it, up to 12.
For all years, previous years (without a specific duration), or across years use
comparison_dimensions containing year.
An unnamed company is fine for a topic search. Require clarification for unresolved
references or an unspecified entity essential to a company-specific question.
Use unsupported for unrelated questions. Do not answer the question.
"""


def labels(data, name, limit=12):
    values = data.get(name)
    if not isinstance(values, list) or len(values) > limit or not all(
        isinstance(value, str) and 0 < len(value.strip()) <= 100 for value in values
    ):
        raise InvalidAgentResponse(f"Invalid {name}")
    return list(dict.fromkeys(value.strip() for value in values))


def understand_query(user_query: str) -> QueryUnderstanding:
    data = complete(SYSTEM_PROMPT, user_query, schema=QUERY_SCHEMA)
    intent, status = data.get("intent"), data.get("status")
    if not isinstance(status, str) or status not in ("ready", "clarification_required", "unsupported"):
        raise InvalidAgentResponse("Invalid query status")
    if status != "ready":
        return {"status": status}
    if not isinstance(intent, str) or intent not in INTENTS:
        raise InvalidAgentResponse("Invalid intent")
    years = labels(data, "years")
    if not all(re.fullmatch(r"[12][0-9]{3}", year) for year in years):
        raise InvalidAgentResponse("Invalid year filter")
    dimensions = labels(data, "comparison_dimensions")
    if set(dimensions) - {"company", "year", "role", "topic"}:
        raise InvalidAgentResponse("Invalid comparison dimension")
    period = data.get("relative_period")
    if period is not None and (
        not isinstance(period, str) or not re.fullmatch(r"last_([1-9][0-9]?)_years", period)
    ):
        raise InvalidAgentResponse("Invalid relative period")
    prediction = data.get("requires_prediction")
    if not isinstance(prediction, bool):
        raise InvalidAgentResponse("Invalid prediction flag")
    result: ReadyQuery = {
        "intent": intent, "status": status, "relative_period": period,
        "requires_prediction": prediction, "years": years, "comparison_dimensions": dimensions,
        "companies": labels(data, "companies"), "roles": labels(data, "roles"), "topics": labels(data, "topics"),
    }
    return result
