import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

NVIDIA_MODEL = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-super-vl-120b-a12b")
NVIDIA_TIMEOUT = int(os.getenv("NVIDIA_TIMEOUT", "60"))
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "deepseek-r1:7b")
OLLAMA_PORT = int(os.getenv("OLLAMA_PORT", "11434"))
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "150"))
OLLAMA_CONTEXT = int(os.getenv("OLLAMA_CONTEXT", "4096"))
DB_PATH = ROOT / "chroma_db"
COLLECTION = "interview_experiences"
EMBED_MODEL = "qwen3-embedding:0.6b"
EMBED_DIMENSION = 1024
MAX_TASKS = 12
MAX_QUESTION = 1200
