from uuid import UUID

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends,
    BackgroundTasks,
)

from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Document

from app.document.processor import process_pdf


router = APIRouter(prefix="/api/documents",tags=["Documents"])

MAX_FILE_SIZE = 15 * 1024 * 1024

@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 15 MB limit.",
        )

    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file.",
        )

    document = Document(
        filename=file.filename,
        file_size=len(pdf_bytes),
        status="PENDING",
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    background_tasks.add_task(
        process_pdf,
        document.id,
        pdf_bytes,
    )

    return {
        "message": "PDF uploaded successfully.",
        "document_id": str(document.id),
        "filename": document.filename,
        "status": document.status,
    }


@router.get("/")
def list_documents(db: Session = Depends(get_db)):
    documents = db.query(Document).order_by(
        Document.created_at.desc()
    ).all()
    return documents


@router.get("/{document_id}")
def get_document(document_id: UUID,db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )
    return document