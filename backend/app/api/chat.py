from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.database.connection import get_db
from app.database.models import Document

from app.gateway.tiers.tier_zero import execute_tier_zero


router = APIRouter(prefix="/api/chat",tags=["Chat"])

class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    document_id: UUID | None = None

@router.post("/execute")
def execute_query(request: ChatRequest,db: Session = Depends(get_db)):
    if request.document_id:
        document = db.get(Document, request.document_id)
        if not document:
            raise HTTPException(
                status_code=404,
                detail="Document not found.",
            )
        if document.status != "READY":
            raise HTTPException(
                status_code=409,
                detail="Document is not ready.",
            )

    result = execute_tier_zero(
        db=db,
        query=request.query,
        document_id=request.document_id,
    )
    return result