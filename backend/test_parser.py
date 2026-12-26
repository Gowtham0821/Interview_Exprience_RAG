"""from parser import *
path="Interview Experiences\\2k21 - Interview Experiences\\KLA\\SDE ROLE\\KLA Experience - 21PT23.pdf"
pages=create_text(path)
print(pages)
from chunk import *
chunk=create_chunk(pages,path)
print("\n\n\n\n Chunk data: ")
print(chunk)
from embed import *
vector=generate_embed(chunk)
print("\n\n\n Vector testing :  ")
print(vector)
"""

from reterival import retrieve_chunks

question = "What CP questions were asked in KLA SDE interviews?"

results = retrieve_chunks(
    question=question,
    top_k=5,
    company="KLA",
    year="2023",
    role="SDE"
)
print(results)
for index, result in enumerate(results, start=1):

    print(f"\n--- Result {index} ---")

    print("Metadata:", result["metadata"])
    print("Distance:", result["distance"])
    print("Text:", result["text"])
