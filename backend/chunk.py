def create_chunk(pages,source,ch_s=400,over=200):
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