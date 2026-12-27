from pathlib import Path
from parser import create_text
from embed import generate_embed
from chroma import *
from chunk import  create_chunk
BASE_DIR=Path(__file__).resolve().parent.parent
DOC_DIR=BASE_DIR/"Interview Experiences" #you can add your own knowledge document
BATCH_SIZE=32
def extract_meta(path):
    rel_path=path.relative_to(DOC_DIR)
    parts=rel_path.parts
    if len(parts)==2: raise ValueError(f"Missing year folder {rel_path}")
    if len(parts)==3:
        year,company,filename=parts
        role="Not specified"
    elif len(parts)==4:
        year,company,role,filename=parts
    else:
        raise ValueError(f"Unexpected structure : {rel_path}")
    return {
        "year": year,
        "company": company,
        "role": role,
        "source": rel_path.as_posix()
    }
def ingest_document():
    pdf_files=sorted(DOC_DIR.rglob("*.pdf"))
    if not pdf_files:
        print("No PDF files found.")
        return

    print(f"Found {len(pdf_files)} PDF files.")

    total_chunks = 0
    for path in pdf_files:
        try:
            met=extract_meta(path)
            pages=create_text(str(path))
            if not pages: continue
            chunks=create_chunk(pages,source=met["source"])
            for chunk in chunks:
                chunk.update({
                    "year":met["year"],
                    "company":met["company"],
                    "role":met["role"]
                })
            if not chunks: continue
            for start in range(0,len(chunks),BATCH_SIZE):
                batch=chunks[start:start+BATCH_SIZE]
                em=generate_embed(batch)
                store_chunk(batch,em)
        except Exception as error:
            print(f"Failed {path} : {error}")
            continue
    print("\nINGESTION SUMMARY ")
    print(f"Total PDFs discovered: {len(pdf_files)}")
    print(f"Total chunks stored: {total_chunks}")
    print(f"Total records in ChromaDB: {get_count()}")
if __name__=="__main__":
    ingest_document()

