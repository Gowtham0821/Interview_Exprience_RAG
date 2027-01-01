def create_chunk(pages,source,ch_s=400,over=200):
    if not 0 <= over < ch_s:
        raise ValueError("Require 0 <= overlap < chunk size.")
    chunk=[]
    for page in pages:
        text=page["text"]
        pg=page["page_number"]
        i=0
        ind=0
        while i<len(text):
            end=i+ch_s
            para=text[i:end].strip()
            if para:
                chunk.append({
                    "chunk_id":f"{source}_p{pg}_c{ind}",
                    "source":source,
                    "page_number":pg,
                    "text":para
                })
                ind+=1
            i+=ch_s-over
    return chunk


def merge_overlap(first, second, max_length):
    if second in first:
        return first
    if first in second:
        return second
    # The indexed windows overlap by about 200 characters.
    for left, right in ((first, second), (second, first)):
        minimum = max(120, len(left) + len(right) - max_length)
        for size in range(min(len(left), len(right)), minimum - 1, -1):
            if left[-size:] == right[:size]:
                return left + right[size:]
    return None
