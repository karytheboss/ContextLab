# CLAUDE.md — ContextLab project memory

Read this file first in every session. It is the entry point for any developer or AI assistant. Do not rely on earlier chat history: everything needed to continue is in the repository.

## What this project is
ContextLab is a small HotpotQA retrieval-augmented generation (RAG) experiment. A learned "utility" model scores retrieved sentence chunks, and an "adaptive" rule picks how many to pass to a generator, compared with fixed top-3 / top-8 baselines. The long-term research direction is in `docs/RESEARCH_PLAN.md`. It is a hypothesis, not a result.

## Read order for a new session
1. `docs/HANDOFF.md` — the exact next task and the last session's state.
2. `docs/PROJECT_STATE.md` — what exists, what works, what is verified.
3. `docs/DECISIONS.md` — decisions already made. Do not relitigate them.
4. `docs/ARCHITECTURE.md`, `docs/RESEARCH_PLAN.md`, `docs/EXPERIMENT_REGISTRY.md` — as needed.
5. `docs/REPRODUCIBILITY_ROADMAP.md` and `docs/COLLABORATION.md` — before planning work or opening a PR.

## Repository map (verified from source)
- `adaptive_rag/pipeline.py` — phases 1–5 (data, retrieval, labels, XGBoost, selection, generation eval).
- `adaptive_rag/service.py` — live inference (`answer_query`, `compare_query`, `evaluate_five`).
- `adaptive_rag/api.py` — FastAPI app; `cli.py` / `__main__.py` — CLI.
- `artifacts/` — committed Phase 1–4 outputs plus a one-query pilot. `hotpot.faiss` is NOT committed.
- `demo-ui/` — Vite + React demo; 75-question numbers are hardcoded in `src/App.jsx`.
- `notebooks/phase5_google_colab.ipynb`, `scripts/package_colab_demo.py` — Colab GPU run and bundling.
- `docs/` — project memory (this documentation set).

## Commands (artifact paths resolve from the repo root, see R10; `CONTEXTLAB_ARTIFACTS` overrides)
```bash
python -m adaptive_rag phase1 --limit 500   # needs network + HF datasets; slow on CPU
python -m adaptive_rag phase2 && python -m adaptive_rag phase3 && python -m adaptive_rag phase4
python -m adaptive_rag phase5 [--limit N]   # needs a 3.8B model; GPU strongly advised
python -m adaptive_rag api                  # FastAPI on 127.0.0.1:8000
cd demo-ui && npm install && npm run dev    # UI; `npm run build && npm run test:sites` before hosting handoff
```
These commands were read from the code. They have NOT been executed in this cloud environment (see `docs/PROJECT_STATE.md`).

## Working rules
1. **Truthfulness first.** Never invent results, citations, experiments or components. Label every claim *verified* (read from code/artifacts or run and logged) or *unverified* (assumed).
2. **Hardcoded UI numbers are not experimental evidence.** The 75-question table in `demo-ui/src/App.jsx` has no committed source output. Treat it as *reported, unreproduced* until `generation_results.json` for that run is committed or regenerated.
3. **No novelty claims** until the literature review in `docs/RESEARCH_PLAN.md` §8 is done and recorded.
4. **No refactor of the existing pipeline without an approved decision in `docs/DECISIONS.md`.** Phase 0 is documentation-only. Existing behaviour must stay reproducible; new algorithms go behind new modules/flags, not in place of old ones.
5. **Do not delete or overwrite committed artifacts.** Write new outputs to a new, run-ID-named directory (see `docs/EXPERIMENT_REGISTRY.md`).
6. **Do not change `requirements.txt` casually.** Dependency changes need a DECISIONS entry.
7. **Never commit** model weights, `*.faiss`, zips, `.env*` or secrets. Large outputs go to Drive/Releases, referenced by hash in the registry.
8. **Expensive runs** (phase 5, GPU, full phase 1) require explicit approval from the human owner first.
9. **Do not create PRs, push, or commit unless asked.** Branch rules are in `docs/COLLABORATION.md`.
10. **End every session** by updating `docs/HANDOFF.md` (exact next task) and, if facts changed, `docs/PROJECT_STATE.md`.

## Current phase
Phase 0 and Milestone 1 are merged into `main` (`ee1772b`). R10 (CWD-independent artifact paths) is on branch `fix/artifact-path-resolution` (PR into `main`, not yet merged). The research implementation has not started. The next task is in `docs/HANDOFF.md`.
