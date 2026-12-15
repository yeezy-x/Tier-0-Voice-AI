from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import text
from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db

from app.core.config import settings

from app.api.upload import router as upload_router
from app.api.retrieval import router as retrieval_router
from app.api.chat import router as chat_router

app = FastAPI(
    title=settings.APP_NAME,
    description="Voice-first document intelligence with intelligent execution routing.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload_router)
app.include_router(retrieval_router)
app.include_router(chat_router)

@app.get("/")
async def root():
    return {
        "message": "Welcome to Tier Zero",
        "status": "running",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "tier-zero-backend",
    }

@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed",
        )