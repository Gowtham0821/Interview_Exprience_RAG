from parser import *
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