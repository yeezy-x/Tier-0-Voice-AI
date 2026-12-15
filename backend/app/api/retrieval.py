from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Document

from app.document.retriever import retrieve_chunks

router = APIRouter(prefix="/api/retrieval",tags=["Retrieval"])

@router.get("/{document_id}/search")
def search_document(document_id: UUID,
    query: str = Query(..., min_length=2),
    limit: int = Query(default=5, ge=1, le=10),
    db: Session = Depends(get_db)
):
    document = db.get(Document, document_id)
    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found.",
        )

    if document.status != "READY":
        raise HTTPException(
            status_code=409,
            detail="Document is not ready for retrieval.",
        )

    chunks = retrieve_chunks(
        db=db,
        query=query,
        document_id=document_id,
        limit=limit,
    )

    return {
        "query": query,
        "document_id": str(document_id),
        "total_results": len(chunks),
        "llm_calls": 0,
        "strategy": "POSTGRES_FULL_TEXT_SEARCH",
        "results": chunks,
    }