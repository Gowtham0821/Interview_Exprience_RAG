import pymupdf
def create_text(path):
    doc=pymupdf.open(path)
    pages=[]
    try:
        for no,pg in enumerate(doc,start=1):
            text=pg.get_text("text").strip()
            if not text: continue
            pages.append({
                "page_number":no,
                "text":text
            })
    finally:
        doc.close()
    return pages
