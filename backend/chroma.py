import chromadb
from pathlib import Path
BASE_DIR=Path(__file__).resolve().parent.parent
print(BASE_DIR)
DB_PATH=BASE_DIR/"chroma_db"