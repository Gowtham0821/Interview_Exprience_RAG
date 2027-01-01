import json
import os

import requests

from backend.config import NVIDIA_MODEL, NVIDIA_TIMEOUT

URL = "https://integrate.api.nvidia.com/v1/chat/completions"
NEMOTRON_SUPER = "nvidia/nemotron-3.5-super-vl-120b-a12b"


class InvalidAgentResponse(ValueError):
    """An inference response failed validation."""


def complete(system_prompt, user_message, *, schema=None):
    key = os.getenv("NVIDIA_API_KEY")
    if not key:
        raise RuntimeError("NVIDIA_API_KEY is missing")
    response_format = {"type": "json_object"}
    if schema is not None:
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": "interview_agent", "schema": schema, "strict": True},
        }
    options = {"reasoning_effort": "none"} if NVIDIA_MODEL == NEMOTRON_SUPER else {}
    response = requests.post(
        URL,
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": NVIDIA_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "temperature": 0.1,
            "max_tokens": 2048,
            "stream": False,
            "response_format": response_format,
            **options,
        },
        timeout=(5, NVIDIA_TIMEOUT),
        allow_redirects=False,
    )
    response.raise_for_status()
    if not response.ok or response.is_redirect:
        raise InvalidAgentResponse("Unexpected NVIDIA response")
    try:
        result = json.loads(response.json()["choices"][0]["message"]["content"])
    except (KeyError, IndexError, ValueError, TypeError) as error:
        raise InvalidAgentResponse("Invalid NVIDIA JSON") from error
    if not isinstance(result, dict):
        raise InvalidAgentResponse("Expected a NVIDIA JSON object")
    return result
