import os
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
import logging
from contextlib import asynccontextmanager
from threading import Thread

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Core database and models (preserves backward compatibility with root imports)
from database import engine, Base, init_db
import models  # Ensures all 10 entity models are registered on Base.metadata

# Routers
from app.routers import (
    auth_router,
    system_router,
    profile_router,
    rag_router,
    interview_router,
    learner_router,
    recommendation_router,
    admin_router,
    coding_router,
)
from app.core.config import PROJECT_NAME, API_VERSION, CORS_ORIGINS
from app.rag.embeddings import EmbeddingService

logger = logging.getLogger("smartinterview.startup")


def _warm_embedding_model() -> None:
    try:
        from app.rag.vector_store import get_shared_vector_store
        from app.services.evaluation_service import AnswerEvaluationService

        # 1. Warmup embedding model
        EmbeddingService.get_instance().embed_text("SmartInterview startup warm-up.")

        # 2. Warmup FAISS indexes for all active subjects
        store = get_shared_vector_store()
        for subj in ["CN", "DAA", "SE", "WT"]:
            try:
                store.get_or_load_index(subj)
            except Exception:
                pass

        # 3. Warmup evaluator
        evaluator = AnswerEvaluationService()
        evaluator.calculate_semantic_similarity("TCP connection", "Transmission Control Protocol is connection-oriented.")
        logger.info("AI embedding model, FAISS stores, and evaluator warmed up successfully.")
    except Exception:
        logger.exception("AI warm-up encountered an issue; requests will load on-demand.")


@asynccontextmanager
async def lifespan(_app):
    Thread(
        target=_warm_embedding_model,
        name="smartinterview-embedding-warmup",
        daemon=True,
    ).start()
    yield

# Safely initialize database and upgrade any legacy schema
init_db()

# Auto-seed admin user if ADMIN_EMAIL & ADMIN_PASSWORD are configured in .env
from app.core.database import SessionLocal
from app.services.auth_service import AuthService
with SessionLocal() as _db:
    AuthService.seed_admin_if_configured(_db)

# FastAPI application initialization
app = FastAPI(
    title=f"{PROJECT_NAME} Backend",
    version=API_VERSION,
    description="SmartInterview - Agentic Adaptive Technical Interview System Backend",
    lifespan=lifespan,
)

from pathlib import Path
from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(system_router)
app.include_router(profile_router)
app.include_router(rag_router)
app.include_router(interview_router)
app.include_router(learner_router)
app.include_router(recommendation_router)
app.include_router(admin_router)
app.include_router(coding_router)

frontend_dist = Path(__file__).resolve().parent / "frontend" / "dist"
assets_dist = frontend_dist / "assets"

if assets_dist.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dist)), name="assets")

if frontend_dist.exists():
    app.mount("/ui", StaticFiles(directory=str(frontend_dist), html=True), name="ui")


@app.get("/api")
def api_status():
    return {
        "status": "online",
        "project": PROJECT_NAME,
        "version": API_VERSION,
        "message": "SmartInterview backend is running!",
        "docs_url": "/docs",
        "ui_url": "/ui" if frontend_dist.exists() else "Run frontend in dev mode",
    }


@app.get("/")
def home(request: Request):
    index_path = frontend_dist / "index.html"
    accept = request.headers.get("accept", "")
    if "text/html" in accept and index_path.exists():
        return FileResponse(str(index_path))
    return api_status()



if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)