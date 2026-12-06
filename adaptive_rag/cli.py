from __future__ import annotations

import argparse

from . import pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Adaptive utility-aware HotpotQA RAG MVP")
    sub = parser.add_subparsers(dest="phase", required=True)
    p1 = sub.add_parser("phase1", help="Build HotpotQA corpus, embeddings, FAISS index, and top-15 candidates")
    p1.add_argument("--limit", type=int, default=500)
    p1.add_argument("--embedding-model", default=pipeline.MODEL_NAME)
    sub.add_parser("phase2", help="Generate weak labels and six features")
    sub.add_parser("phase3", help="Train utility classifier")
    sub.add_parser("phase4", help="Apply predicted-utility gap cutoff")
    p5 = sub.add_parser("phase5", help="Run fixed-3, fixed-8, and adaptive generation")
    p5.add_argument("--model", default="microsoft/Phi-3-mini-4k-instruct")
    p5.add_argument("--limit", type=int, default=None, help="Optional held-out query cap for a quick timing pilot")
    api = sub.add_parser("api", help="Run optional FastAPI demo")
    api.add_argument("--host", default="127.0.0.1")
    api.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.phase == "phase1":
        pipeline.phase1(args.limit, args.embedding_model)
    elif args.phase == "phase2":
        pipeline.phase2()
    elif args.phase == "phase3":
        pipeline.phase3()
    elif args.phase == "phase4":
        pipeline.phase4()
    elif args.phase == "phase5":
        pipeline.phase5(args.model, args.limit)
    elif args.phase == "api":
        import uvicorn
        uvicorn.run("adaptive_rag.api:app", host=args.host, port=args.port, reload=False)
