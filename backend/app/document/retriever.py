import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import DocumentChunk


STOP_WORDS = {
    "what", "is", "the", "a", "an", "of", "in",
    "on", "to", "for", "and", "or", "how",
    "does", "do", "can", "could", "would",
    "please", "explain", "tell", "me", "about",
    "find", "show", "give", "according", "mentioned",
}


def normalize_query(query: str) -> str:
    words = re.findall(r"\b[a-zA-Z0-9]+\b", query.lower())
    filtered = [
        word for word in words
        if word not in STOP_WORDS
    ]
    return " ".join(filtered)


def retrieve_chunks(db: Session,query: str,document_id=None,limit: int = 5):
    normalized_query = normalize_query(query)
    if not normalized_query:
        return []
    search_vector = func.to_tsvector("english",DocumentChunk.content)
    search_query = func.plainto_tsquery("english",normalized_query)
    rank = func.ts_rank(search_vector,search_query)
    statement = (
        select(
            DocumentChunk,
            rank.label("relevance_score"),
        )
        .where(search_vector.op("@@")(search_query))
        .order_by(rank.desc())
        .limit(limit)
    )

    if document_id:
        statement = statement.where(DocumentChunk.document_id == document_id)
    results = db.execute(statement).all()
    return [
        {
            "chunk_id": str(chunk.id),
            "document_id": str(chunk.document_id),
            "content": chunk.content,
            "page_number": chunk.page_number,
            "chunk_index": chunk.chunk_index,
            "relevance_score": float(score),
        }
        for chunk, score in results
    ]