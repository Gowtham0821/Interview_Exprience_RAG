
import os
import requests
from dotenv import load_dotenv

load_dotenv(".env")

API_KEY = os.getenv("NVIDIA_API_KEY")

if not API_KEY:
    raise ValueError("NVIDIA_API_KEY not found!")

URL = "https://integrate.api.nvidia.com/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

payload = {
    "model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "messages": [
        {
            "role": "user",
            "content": "Hello! Introduce yourself."
        }
    ],
    "temperature": 0.6,
    "max_tokens": 1024,
    "stream": False
}

try:
    response = requests.post(
        URL,
        headers=headers,
        json=payload,
        timeout=180
    )

    response.raise_for_status()

    result = response.json()

    print("Model response:")
    print(result["choices"][0]["message"]["content"])

except requests.exceptions.HTTPError as error:
    print("HTTP Error:", error)
    print("Server response:", response.text)

except requests.exceptions.RequestException as error:
    print("Request failed:", error)
