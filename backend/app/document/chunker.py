def chunk_pages(pages: list[dict],chunk_size: int = 3000,overlap: int = 300) -> list[dict]:
    chunks = []
    for page in pages:
        text = page["text"]
        page_number = page["page_number"]
        start = 0
        chunk_index = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({
                    "content": chunk_text,
                    "page_number": page_number,
                    "chunk_index": chunk_index,
                })
                chunk_index += 1
            if end == len(text):
                break
            start = end - overlap
    return chunks