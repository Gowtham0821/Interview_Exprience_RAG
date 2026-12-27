
import os
import json
import requests
from dotenv import load_dotenv
from query import understand_query

load_dotenv()

API_KEY = os.getenv("NVIDIA_API_KEY")

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"


SYSTEM_PROMPT = """
You are a retrieval planning agent for an internship
interview-experience RAG application.

Generate one semantic search query for each retrieval task.

Use the user's question and task metadata to create
specific, relevant search queries.

Do not invent companies, years, roles or topics.
Do not change the provided task metadata.

Return only valid JSON in this structure:

{
    "retrieval_tasks": [
        {
            "company": null,
            "year": null,
            "role": null,
            "topics": [],
            "search_query": ""
        }
    ]
}
Rule:
 If the year is specified all then create a seperate json from 2019 to 2023

Include exactly one output task for each input task.
"""


def plan_retrieval(user_query, query_plan, top_k=5):

    if query_plan["status"] != "ready":
        return []

    companies = query_plan["companies"] or [None]
    years = query_plan["years"] or [None]
    roles = query_plan["roles"] or [None]
    topics = query_plan["topics"]
    input_tasks = []

    for company in companies:
        for year in years:
            for role in roles:
                input_tasks.append({
                    "company": company,
                    "year": year,
                    "role": role,
                    "topics": topics
                })

    user_message = f"""
User question:
{user_query}

Input retrieval tasks:
{json.dumps(input_tasks)}
"""

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        "temperature": 0.1,
        "max_tokens": 1200,
        "stream": False
    }

    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=180
    )

    response.raise_for_status()

    content = response.json()["choices"][0]["message"]["content"]

    result = json.loads(content)

    for task in result["retrieval_tasks"]:
        task["top_k"] = top_k

    return result


if __name__ == "__main__":

    user_query = input("Enter query: ")

    query_plan = understand_query(user_query)

    result = plan_retrieval(user_query, query_plan)

    print(json.dumps(result, indent=4))
