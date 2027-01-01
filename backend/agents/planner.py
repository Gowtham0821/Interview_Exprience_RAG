import json
from datetime import date
from itertools import product

from backend.agents.cloud import InvalidAgentResponse, complete
from backend.config import MAX_TASKS
from backend.state import QueryUnderstanding, RetrievalPlan, RetrievalTask

SYSTEM_PROMPT = """
Write concise semantic search queries for historical interview reports. Return
a JSON object with a search_queries array of strings, one per slot, in input order.
Focus each search on the question and the supplied filters. Do not answer the student.
"""
PLAN_SCHEMA = {
    "type": "object", "required": ["search_queries"], "additionalProperties": False,
    "properties": {"search_queries": {"type": "array", "items": {"type": "string"}}},
}


class ScopeTooBroad(ValueError):
    """A request needs more groups than can fit in one answer."""


def plan_retrieval(
    user_query: str, query_plan: QueryUnderstanding, indexed_years: list[str], top_k: int = 5
) -> RetrievalPlan:
    if query_plan["status"] != "ready":
        return {"retrieval_tasks": []}
    years = query_plan["years"]
    if not years and query_plan["relative_period"]:
        duration = int(query_plan["relative_period"].split("_")[1])
        current = date.today().year
        first = current - duration + 1
        years = [year for year in indexed_years if first <= int(year) <= current]
        if not years:
            return {"retrieval_tasks": [], "outside_period": True}

    expand_years = not years and (
        "year" in query_plan["comparison_dimensions"] or query_plan["intent"] == "year_analysis"
    )
    companies = query_plan["companies"] or [None]
    roles = query_plan["roles"] or [None]
    if len(companies) * len(roles) * max(1, len(indexed_years) if expand_years else len(years)) > MAX_TASKS:
        raise ScopeTooBroad("Please narrow the companies, years, or roles in your question.")
    topics = query_plan["topics"]
    # Indexed labels and years inferred from the local collection stay local.
    cloud_years = query_plan["years"] or [None]
    slots = [
        {"company": company, "year": year, "role": role, "topics": topics}
        for company, year, role in product(companies, cloud_years, roles)
    ]
    response = complete(
        SYSTEM_PROMPT, json.dumps({"question": user_query, "slots": slots}), schema=PLAN_SCHEMA
    )
    searches = response.get("search_queries")
    if not isinstance(searches, list) or len(searches) != len(slots) or not all(
        isinstance(search, str) and 0 < len(search.strip()) <= 500 for search in searches
    ):
        raise InvalidAgentResponse("Invalid retrieval search queries")
    local_years = (indexed_years if expand_years else years) or [None]
    tasks: list[RetrievalTask] = [
        {
            "company": slot["company"], "year": year, "role": slot["role"], "topics": topics,
            "search_query": search.strip(), "top_k": top_k,
        }
        for slot, search in zip(slots, searches)
        for year in ((slot["year"],) if slot["year"] else local_years)
    ]
    return {"retrieval_tasks": tasks}
