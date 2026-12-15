import fitz

def extract_pdf_text(pdf_bytes: bytes) -> tuple[list[dict], int]:
    pages=[]
    document=fitz.open(stream=pdf_bytes,filetype="pdf")
    try:
        for page_number, page in enumerate(document, start=1):
            text = page.get_text("text")
            cleaned_text = "\n".join(
                line.strip()
                for line in text.splitlines()
                if line.strip()
            )
            if cleaned_text:
                pages.append({"page_number": page_number,"text": cleaned_text})
        return pages, document.page_count
    finally:
        document.close()
