# RESEARCH_PLAN

Working title (hypothesis, not a claim): **Query- and Evidence-Set-Aware Utility Optimization for Budgeted Retrieval-Augmented Generation.**

Status: formulation only. No part of this has been implemented or tested. **No novelty is claimed**; see §8. All formulas below are proposals to be tested, and may be wrong.

## 1. Problem
Given a question q, a candidate pool C = {c_1..c_n} (n = 15 in the current pipeline), and a token budget B, choose an ordered subset S ⊆ C so that a fixed generator answers correctly while using few tokens. The baseline in the repo scores chunks pointwise and cuts by largest probability gap (`ARCHITECTURE.md` §3).

Baselines to keep: fixed top-k (k=3, 8), the v0 adaptive rule, and (to add) token-matched variants of each.

## 2. Components to formalize

### 2.1 Contextual Marginal Utility Estimation
Pointwise utility today: u(c | q) ≈ P(label=1 | f(q,c)).
Proposal: estimate the **marginal** utility of adding c to an existing set S:
Δ(c | q, S) = U(S ∪ {c}; q) − U(S; q), where U is a task-utility of a set (e.g. expected answer F1, or probability that S contains all supporting facts).
Candidate estimators: (a) features of c conditioned on S (similarity to S, coverage of query terms not yet covered by S); (b) a learned model on (q, S, c) → Δ; (c) generator-based Δ labels (expensive, only for a small calibration subset).
Open: what is U's training signal? The v0 weak label is itself noisy (§ROADMAP R3), so label quality must be fixed first.
Hypothesis H1: marginal-utility selection beats pointwise-utility selection at equal token budget.

### 2.2 Evidence Complementarity and Redundancy
v0 has one redundancy feature (max cosine to another candidate). HotpotQA is multi-hop, so useful chunks are often *complementary* (a bridge entity links two facts) not just non-redundant.
Proposal: define pair features r(c_i,c_j) (redundancy: embedding similarity) and k(c_i,c_j | q) (complementarity: e.g. entity/title overlap bridging, or joint-retrieval gain). Use them in a set objective such as
U(S) = Σ_{c∈S} u(c|q) + λ Σ_{i<j∈S} k_ij − μ Σ_{i<j∈S} r_ij  (submodular-style greedy selection if the terms allow).
Hypothesis H2: modelling complementarity improves supporting-fact recall at fixed budget on multi-hop questions.
Evaluation: supporting-fact recall/precision at budget, with gold supporting facts from HotpotQA (already in `candidates.json`).

### 2.3 Query-Adaptive Context Budget Optimization
v0 budget = cutoff+5 from a probability gap (observed 6–9 chunks on test; never below 6). It is not a controlled budget.
Proposal: choose the budget per query, b(q) ≤ B_max, by optimizing expected utility minus a token cost: argmax_S U(S;q) − γ·tokens(S), sweeping γ to draw quality-vs-tokens curves; compare to fixed-k at **equal average tokens**.
Hypothesis H3: at equal mean tokens, adaptive budgets dominate fixed-k.
Needed first: token-matched evaluation harness (ROADMAP R4).

### 2.4 Evidence Sufficiency
Define sufficiency of a set S for q: σ(S, q) = 1 if S contains enough information to answer (operationally: all HotpotQA supporting facts present, or a verifier/generator judges it so). Use σ̂ as (a) a stopping criterion when adding evidence, (b) an abstention signal.
Caveat: "contains all supporting facts" is only a proxy; answer-in-context also holds for yes/no questions trivially (27/500 examples are yes/no).
Hypothesis H4: stopping on σ̂ yields lower token use than gap-based stopping at the same answer quality.

### 2.5 Confidence Calibration
v0 uses raw `predict_proba` from XGBoost trained with class imbalance (16.5% positives) and no calibration. Gap-based cutoffs on uncalibrated scores are fragile.
Proposal: calibrate u (Platt / isotonic on validation queries) and measure ECE/Brier; examine whether calibrated utilities improve cutoffs and sufficiency estimates; optionally conformal-style guarantees on recall of gold evidence (to be reviewed in §8 before use).
Hypothesis H5: calibration improves budget selection and reduces over/under-retrieval.

## 3. Experiment ladder (cheap → expensive)
1. **Retrieval-only (no LLM)**: supporting-fact recall/precision/set-F1 vs tokens, for v0 pointwise vs new set-aware selectors. CPU, minutes. Tests H1, H2, H5.
2. **Budget curves (no LLM)**: tokens vs evidence recall; token-matched fixed-k. Tests H3.
3. **Generator evaluation (LLM, GPU)**: EM/F1 on held-out queries at matched tokens, with bootstrap CIs. Only after 1–2 show an effect.
4. **Scale**: more than 500 questions; HotpotQA validation split held out; second dataset (e.g. another multi-hop QA set) — choice deferred and to be justified in literature review.

## 4. Metrics
Retrieval: supporting-fact recall@budget, precision, set-F1, nDCG. Generation: EM, F1. Efficiency: mean/percentile context tokens, latency. Calibration: ECE, Brier, reliability curves. Always paired with CIs (ROADMAP R8).

## 5. Required controls
Token-matched fixed-k; same context ordering across conditions; same prompt; same generator; same seeds; label-leakage-free labels; test split touched once per frozen configuration.

## 6. Risks
- n=75 test queries is too small to detect small differences (EM changes by one question; see PROJECT_STATE).
- Labels noisy and partly answer-string based (31.8% of positives, PROJECT_STATE §2).
- Generator (Phi-3 mini, 48 tokens) may be the bottleneck, masking selection effects (reported F1 ≈ 0.14–0.17 is low [unreproduced]).
- Set-aware models may overfit 350 training queries.

## 7. Milestones
M0 Docs (this phase). M1 Reproducible baseline + evaluation harness (ROADMAP P0–P1). M2 Retrieval-only comparison of selectors (H1, H2). M3 Budget optimization + calibration (H3, H5). M4 Sufficiency (H4). M5 Generator evaluation with statistics. M6 Write-up only if effects survive.

## 8. Literature review (REQUIRED, NOT DONE)
Status: **not started**. Before any novelty claim, survey and record (with verified citations) at least: diversity-aware / set-aware reranking (e.g. MMR-style methods); learned context/passage selection and reranking for RAG; adaptive retrieval and adaptive-k / dynamic context-size methods; evidence sufficiency and abstention in RAG; calibration of retrieval/reranker scores and conformal approaches; multi-hop evidence-chain retrieval on HotpotQA; context compression and token-budgeted RAG. Record findings in a new `docs/LITERATURE.md` with: citation (verified), claim, relevance, overlap with each of H1–H5. Do not cite from memory without verifying.

## 9. Open questions
Choice of U (evidence-based vs generator-based); how to label marginal utility cheaply; whether complementarity needs entity linking (new dependency → DECISIONS entry); which second dataset.
