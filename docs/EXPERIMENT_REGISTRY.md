# EXPERIMENT_REGISTRY

One entry per run, append-only. A result counts as verified only if a run entry links to committed or hashed outputs. Nothing here may be filled in from memory.

## Entry template
```
### EXP-NNN — <short title>
- Date / author / branch / git SHA:
- Purpose & hypothesis (link RESEARCH_PLAN H#):
- Command (exact):
- Config file & seeds:
- Environment (hardware, Python, package versions, model IDs/revisions, dataset revision):
- Inputs (artifact paths + SHA-256):
- Outputs (path or Drive link + SHA-256):
- Metrics (with CI and n):
- Status: planned | running | complete | failed | invalid
- Verified by (who reran / how):
- Notes / deviations:
```

## Registry

### EXP-000 — v0 phases 1–4 artifacts (imported)
- Date: 2026-12-06 (import; original generation date unknown)
- Provenance: committed under `artifacts/` in commit `d0d5d23` "Import existing ContextLab research prototype". Original command/environment/seeds beyond those in code: **unknown**.
- Facts computable from the files (verified by reading): 500 examples, 20,090 chunks, 7,500 labeled rows (1,235 positive), split 350/75/75, validation AUC 0.834 (`utility_metrics.json`), adaptive selection mean 6.47 chunks on 75 test queries.
- Not verified: that rerunning phases 1–4 reproduces these files; the FAISS index was not committed.
- Status: imported baseline snapshot; **not independently reproduced**.

### EXP-001 — v0 one-query CPU pilot (imported)
- Provenance: `artifacts/pilot_comparison.csv`, `artifacts/pilot_generation_results.json`.
- Result as stored: n=1; EM=0, F1=0 for fixed_top_3 / fixed_top_8 / adaptive; context tokens 129 / 319 / 298; latency 28.8 / 60.9 / 46.6 s (README says CPU-only 16 GB machine).
- Status: imported; n=1 supports no conclusion.

### EXP-002 — v0 "75-question Colab GPU evaluation" (reported, unreproduced)
- Provenance: numbers exist only as constants in `demo-ui/src/App.jsx` (F1 0.143 / 0.169 / 0.161; avg tokens 127 / 335 / 299; EM 0.0133 / 0.0267 / 0.0133; latency ≈ 1.1–1.3 s) and in README/notebook prose. The source `comparison.csv` / `generation_results.json` are **not in the repo**.
- Status: **unverified**. Do not cite as a result. Resolve by (a) obtaining the original Drive outputs (`AI_Memory_RAG_results`), or (b) rerunning phase 5 (ROADMAP R2, needs approval + GPU). Whichever occurs becomes a new EXP entry.

### EXP-007 — Milestone 1: environment install, smoke tests, unit and artifact tests
- Date / branch / base: 2026-12-06, `test/baseline-reproducibility`, from `setup/phase-0-audit` @ `3465a0c`.
- Purpose: roadmap R11 (install), R7 (tests), part of R6 (split regeneration). No hypothesis (infrastructure).
- Commands: `uv venv --python 3.11`; `uv pip install -r requirements.txt`; `uv pip install pytest` (now `requirements-dev.txt`); `HF_HUB_OFFLINE=1 python -m pytest -q`.
- Environment: Linux container, CPU only, CPython 3.11.18, versions in `docs/environment/freeze-py311-2026-12-06.txt`.
- Inputs: committed `artifacts/*.json` (unmodified; `git status` clean for tracked files).
- Outputs: 42 passed in ~1.5 s (two runs). No artifacts written.
- Status: complete. Verified by: same agent, two runs; not yet independently rerun by the second developer.
- Limits: `uv`, not `pip`; Python 3.11 only; no dataset or model download attempted; says nothing about whether phases 1–3 regenerate the artifacts (EXP-003).

## Planned
| ID | Title | Depends on | Cost |
|---|---|---|---|
| EXP-003 | Regenerate FAISS + candidates; compare to EXP-000 (ROADMAP R1) | R10; R11 install done (EXP-007) | CPU, long first run (downloads, embeds 20k chunks) |
| EXP-004 | Label-quality audit: supporting-only vs answer-string labels (R3) | EXP-003 | CPU, minutes |
| EXP-005 | Retrieval-only comparison, token-matched (R4) | R5, EXP-004 | CPU |
| EXP-006 | Phase 5 rerun with bootstrap CIs (R2, R8) | approval, GPU | GPU |

## Conventions
- Run ID: `YYYYMMDD-<initials>-<slug>`; output dir `runs/<run_id>/` (proposed, DECISIONS D-005).
- Always record `git rev-parse HEAD`, `pip freeze` hash, `nvidia-smi` summary if GPU.
- Failed or invalid runs stay in the registry with the reason.
