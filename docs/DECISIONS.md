# DECISIONS

Append-only log. Each entry: ID, date, status (Accepted / Proposed / Superseded), context, decision, consequences. Do not edit past entries; supersede them.

## D-001 — Documentation-only Phase 0 (Accepted, 2026-12-06)
Context: the imported prototype has research and engineering weaknesses (see PROJECT_STATE §3).
Decision: Phase 0 changes documentation only. No source, dependency or artifact changes; no new algorithm.
Consequences: all fixes are scheduled in `REPRODUCIBILITY_ROADMAP.md` and need their own approval.

## D-002 — The existing pipeline is the frozen baseline (Accepted, 2026-12-06)
Decision: current behaviour of `pipeline.py` / `service.py` is the "v0 baseline". New work goes in new modules or behind explicit flags. Where a v0 bug is fixed, the fix is a separate PR and the registry records v0 vs fixed results side by side.
Consequences: baseline numbers stay reproducible; comparisons are honest.

## D-003 — Provenance labels for claims (Accepted, 2026-12-06)
Decision: docs tag claims as verified-by-code, verified-by-artifact, verified-by-run, or unverified. Hardcoded UI numbers are "reported, unreproduced".

## D-004 — No novelty claim before literature review (Accepted, 2026-12-06)
Decision: the research direction is a *hypothesis*. Related work must be surveyed (RESEARCH_PLAN §8) and recorded before any novelty language appears in code, docs, UI or papers.

## D-005 — Run-ID-based outputs, never overwrite artifacts (Proposed, 2026-12-06)
Decision: new experiments write to `runs/<run_id>/` (gitignored) with a committed small manifest (config, git SHA, seeds, metric summary, file hashes) referenced from `EXPERIMENT_REGISTRY.md`. Committed `artifacts/` stays as the v0 snapshot.
Status: needs owner approval before implementation (touches `.gitignore`, CLI paths).

## D-006 — Branching model (Proposed, 2026-12-06)
Decision: see `COLLABORATION.md` §1. Requires the owner to choose the integration branch because the remote currently exposes only `setup/phase-0-audit`; a `main` branch was not visible in this environment [verified: `git branch -a`].

## D-007 — Large files stay out of git (Proposed, 2026-12-06)
Decision: `hotpot.faiss`, model weights, zips and run outputs are regenerated or stored on Drive/Releases; the registry stores SHA-256 and the regeneration command.

## D-008 — Python version (Proposed, 2026-12-06)
Context: README says 3.11/3.12; this container has 3.13.18 [verified]; compatibility of the pinned stack with 3.13 is [U].
Decision pending: pin 3.11 or 3.12 for development after a smoke test (roadmap R11).

## Open questions for the owner
1. Integration branch name (`main`?) and merge policy.
2. Who owns the Colab/GPU budget; where do large artifacts live (Drive folder, GitHub Release)?
3. Is the "75-question Colab GPU result" available from the original author's Drive (`AI_Memory_RAG_results`)? If yes, commit its JSON/CSV as the provenance for the UI numbers.
4. Target venue/timeline for the research direction.

## D-009 — Development-only dependencies in `requirements-dev.txt` (Accepted, 2026-12-06; owner-authorized in Milestone 1)
Decision: `pytest` lives in `requirements-dev.txt` (`pytest>=8,<10`), installed on top of the unchanged `requirements.txt`. Tests must be offline (no network, no model downloads, no GPU) and never write to `artifacts/`.

## D-010 — Milestone 1 branch base (Accepted, 2026-12-06)
Context: `origin/main` was at `d0d5d23` and did not contain the Phase 0 docs [verified: `git ls-remote`]. Decision (owner): `test/baseline-reproducibility` is based on `setup/phase-0-audit` (`3465a0c`); nothing merged into `main`.
Consequence: when `setup/phase-0-audit` is merged to `main`, this branch merges/rebases cleanly (it only adds files plus doc edits on top).

## D-011 — `main` confirmed as the integration branch (Accepted, 2026-12-06; supersedes D-006)
Context: D-006 was written when `main` was not visible in this environment. `origin/main` exists (at `d0d5d23`, the code import, without docs or tests) [verified: `git ls-remote --heads origin`].
Decision (owner): `main` is the integration branch. Branching, naming and PR rules in `COLLABORATION.md` apply with `main` as the base. D-006's remaining content (feature-branch model) stands; only its open question about the integration branch is resolved.
State: `test/baseline-reproducibility` (head `bb85588` at the time of this decision, plus this docs sync) contains Phase 0 and Milestone 1. No merge has happened. D-010 (why Milestone 1 was based on `setup/phase-0-audit`) is preserved unchanged as historical record.
Consequence: the first PR into `main` will come from `test/baseline-reproducibility` and bring Phase 0 and Milestone 1 together, when the owner requests it.

## D-012 — Artifact directory resolution (Accepted, 2026-12-06; owner-requested R10 task)
Context: `pipeline.ARTIFACTS = Path("artifacts")` and `/health`'s own `Path("artifacts")` resolved against the process CWD, so running from any directory other than the repo root read or wrote the wrong place (R10).
Decision: `pipeline.PROJECT_ROOT = Path(__file__).resolve().parents[1]`. `pipeline.ARTIFACTS` is `$CONTEXTLAB_ARTIFACTS` if set and non-blank (`~` expanded; a relative value is taken relative to `PROJECT_ROOT`, never the CWD), else `PROJECT_ROOT / "artifacts"`. It is resolved once at import; every consumer (`pipeline`, `service`, `api./health`) uses `pipeline.ARTIFACTS`. No dependency change.
Consequences: from the repo root, default behaviour is unchanged. The override is the hook for D-005 run directories. Callers that change the env var after import must set `pipeline.ARTIFACTS` themselves (`service.load_retrieval_stack` is `lru_cache`d).
