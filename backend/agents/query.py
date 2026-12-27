
import os
import json
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("NVIDIA_API_KEY")

URL = "https://integrate.api.nvidia.com/v1/chat/completions"

MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"



SYSTEM_PROMPT = """
You are a Query Understanding Agent for a college internship
interview-experience RAG application.

Understand the user's query and extract its intent and filters.
Do not answer the question or retrieve documents.

Supported intents:
- factual
- company_summary
- comparison
- year_analysis
- topic_analysis
- preparation_guidance
- process_analysis
- dataset_overview

Rules:
- Extract explicitly mentioned companies, years and roles.
- Extract topics such as DSA, OOP, DBMS, OS, CN and aptitude.
- Identify relative periods like "last 5 years" or "previous 3 years".
- Store relative periods in relative_period (e.g. "last_5_years").
- Use null if no relative period is mentioned.
- Do not assume unspecified companies or years mean all.
- scope must be one of:
  specified_entities, all_companies, dataset_wide, unspecified.
- Use all_companies only when explicitly requested.
- Use dataset_wide for questions about the entire dataset.
- comparison_dimensions can contain:
  company, year, role, topic.
- Set requires_prediction to true when the user asks
  for a future prediction based on historical data.
- Otherwise, set requires_prediction to false.
- status must be one of:
  ready, clarification_required, unsupported.
- Ask for clarification only when essential information is missing.
- Mark unrelated queries as unsupported.
- Never invent information.
- Return valid JSON only. No Markdown or explanations.
Important Rule:

If year is not specified then all the year section has all year

Return exactly this JSON structure:

{
    "intent": "",
    "companies": [],
    "years": [],
    "relative_period": null,
    "roles": [],
    "topics": [],
    "scope": "",
    "comparison_dimensions": [],
    "requires_prediction": false,
    "status": "",
    "clarification_question": null
}
"""



def understand_query(user_query):

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_query}
        ],
        "temperature": 0.1,
        "max_tokens": 5000,
        "stream": False,
        "response_format":{"type":"json_object"}
    }

    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=180
    )

    response.raise_for_status()
    #print(response.json())
    data = response.json()

    choice = data["choices"][0]
    message = choice["message"]
    content = message.get("content")

    if not content:
        raise ValueError(
        f"Empty model response. "
        f"Finish reason: {choice.get('finish_reason')}"
        )

    return json.loads(content)


if __name__ == "__main__":

    query = input("Enter query: ")

    #understand_query(query)
    result = understand_query(query)

    print(json.dumps(result, indent=4))
