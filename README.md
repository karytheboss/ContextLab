# Adaptive Utility-Aware Context Selection

Small, explainable HotpotQA RAG experiment following the attached build plan. The first run defaults to 500 HotpotQA examples. Data, model, and output paths can be changed on the command line.

## Setup

Use Python 3.11 or 3.12 in a virtual environment, then install `requirements.txt`. Downloading HotpotQA, the sentence-transformer, and the local generation model requires network access the first time. The default Phi-3 Mini generator is CPU-capable but slow on this 16 GB CPU-only machine; generation supports a configurable Hugging Face model ID.

## Phases

1. `python -m adaptive_rag phase1 --limit 500` builds a chunk corpus, MiniLM embeddings, FAISS index, and retrieves top-15 candidates.
2. `python -m adaptive_rag phase2` adds weak labels and six tabular features.
3. `python -m adaptive_rag phase3` trains the XGBoost utility classifier with a query-level 70/15/15 split.
4. `python -m adaptive_rag phase4` predicts utilities and applies largest-gap cutoff plus a buffer of five.
5. `python -m adaptive_rag phase5` runs fixed top-3, fixed top-8, and adaptive generation on held-out queries and writes metrics.
6. `python -m adaptive_rag api` starts the optional FastAPI demo.

## Phase 5 on Google Colab

On this CPU-only 16 GB machine, one Phi-3 comparison query took about 137 seconds across the three conditions. Use the supplied `notebooks/phase5_google_colab.ipynb` to finish the held-out evaluation on a Colab GPU. Upload `adaptive_rag_colab_bundle.zip` when prompted, select a GPU runtime before running the notebook, and save the resulting CSV/JSON to Drive. The notebook expects the Phase 1–4 artifacts included in the bundle.

Artifacts are written under `artifacts/`. The pipeline logs query IDs and features so the data split and decisions can be inspected during review.

## Visual demo

The interactive chat-first comparison screen is in `demo-ui/`. Start it from PowerShell:

```powershell
cd demo-ui
npm install
npm run dev
```

The UI compares the same generator under Fixed Top-3, Fixed Top-8, and Adaptive context selection. It shows the saved 75-question Colab GPU metrics and can send custom questions or a five-question held-out run to the Colab GPU API.

For live inference, build the UI, create `adaptive_rag_demo_colab_bundle.zip` with `python scripts/package_colab_demo.py`, upload that archive in `notebooks/phase5_google_colab.ipynb`, run the five-example export cell if needed, then run the final “Start the interactive GPU demo” cell. Open the URL it prints. The demo link works only while that Colab runtime remains active. Custom questions have no gold answer, so EM/F1 are correctly marked not scored; supported held-out examples show those scores.
