from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

app = FastAPI(title="Adaptive Utility-Aware RAG", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4173", "http://127.0.0.1:4173", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

DEMO_DIR = Path(__file__).resolve().parents[1] / "demo-ui" / "dist" / "client"


class Query(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@app.post("/query")
def query(payload: Query) -> dict:
    """Lightweight demo endpoint; uses saved index/model artifacts."""
    try:
        from .service import answer_query
        return answer_query(payload.question)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=f"Run phases 1-4 first: {exc}") from exc


@app.post("/compare")
def compare(payload: Query) -> dict:
    """Answer one user question under all three context-selection strategies."""
    try:
        from .service import compare_query
        return compare_query(payload.question)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=f"Run phases 1-4 first: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/evaluate-five")
def evaluate_five() -> dict:
    """Run five held-out HotpotQA questions through all three strategies."""
    try:
        from .service import evaluate_five as run_five
        return run_five()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=f"Run phases 1-4 first: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict:
    from . import pipeline

    artifact_dir = pipeline.ARTIFACTS
    ready = all((artifact_dir / name).exists() for name in ("hotpot.faiss", "chunks.json", "utility_xgb.json"))
    return {"status": "ok", "retrieval_artifacts_ready": ready, "ui_ready": DEMO_DIR.exists()}


if DEMO_DIR.exists():
    app.mount("/assets", StaticFiles(directory=DEMO_DIR / "assets"), name="demo-assets")

    @app.get("/", include_in_schema=False)
    def demo() -> FileResponse:
        return FileResponse(DEMO_DIR / "index.html")
