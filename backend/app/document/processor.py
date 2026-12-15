from uuid import UUID

from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from app.database.models import Document, DocumentChunk

from app.document.extractor import extract_pdf_text
from app.document.chunker import chunk_pages

def process_pdf(document_id:UUID, pdf_bytes:bytes):
    db:Session=SessionLocal()
    try:
        document = db.get(Document, document_id)
        if not document:
            return
        document.status="PROCESSING"
        db.commit()

        pages, page_count = extract_pdf_text(pdf_bytes)
        if not pages:
            raise ValueError("No extractable text found. Scanned PDFs are not supported yet.")
        chunks=chunk_pages(pages)
        if not chunks:
            raise ValueError("No content could be chunked")
        db.add_all([
            DocumentChunk(
                document_id=document_id,
                content=chunk["content"],
                page_number=chunk["page_number"],
                chunk_index=chunk["chunk_index"],
            )
            for chunk in chunks
        ])
        document.page_count = page_count
        document.status = "READY"
        document.error_message = None
        db.commit()
    except Exception as error:
        db.rollback()
        document=db.get(Document,document_id)
        if document:
            document.status = "FAILED"
            document.error_message = str(error)[:1000]
            db.commit()
    finally:
        db.close()
