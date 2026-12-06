"""Consistency checks on the committed v0 artifacts (artifacts/*.json). Read-only.

These pin down facts about the imported snapshot (EXP-000). They do NOT show the
artifacts are reproducible from scratch (phase 1-3 not rerun).
"""
from collections import Counter

import pytest

from adaptive_rag import pipeline as p

N_QUERIES, N_CAND = 500, 15


# ---- dataset counts ---------------------------------------------------------
def test_dataset_counts(examples, chunks, candidates, labeled):
    assert len(examples) == N_QUERIES
    assert len(chunks) == 20090
    assert len(candidates) == N_QUERIES
    assert len(labeled) == N_QUERIES * N_CAND == 7500


def test_ids_are_unique_and_aligned(examples, candidates, labeled, chunks):
    ids = [e["id"] for e in examples]
    assert len(set(ids)) == len(ids)
    assert [c["query_id"] for c in candidates] == ids  # phase2 zips these in order
    assert {r["query_id"] for r in labeled} == set(ids)
    assert [c["chunk_id"] for c in chunks] == list(range(len(chunks)))


def test_every_query_has_15_ranked_candidates(candidates, chunks):
    n = len(chunks)
    for row in candidates:
        assert [c["rank"] for c in row["candidates"]] == list(range(1, N_CAND + 1))
        assert all(0 <= c["chunk_id"] < n for c in row["candidates"])
        assert len({c["chunk_id"] for c in row["candidates"]}) == N_CAND


def test_labeled_feature_schema(labeled):
    for r in labeled:
        assert set(r["features"]) == set(p.FEATURES)
        assert r["label"] in (0, 1)


# ---- label counts -----------------------------------------------------------
def test_label_counts(labeled):
    assert sum(r["label"] for r in labeled) == 1235
    assert Counter(r["query_id"] for r in labeled) == {q: N_CAND for q in {r["query_id"] for r in labeled}}


def test_label_composition_characterisation(labeled, chunks, candidates):
    """Characterises the v0 weak label (answer-substring OR supporting fact).

    Not an endorsement: documents that 393/1235 positives are answer-match only
    (roadmap R3). If the label definition changes, this test must be updated
    deliberately together with docs/PROJECT_STATE.md.
    """
    by_id = {c["chunk_id"]: c for c in chunks}
    gold = {c["query_id"]: {tuple(x) for x in c["gold_supporting"]} for c in candidates}
    answer_only = supporting = 0
    for r in labeled:
        if not r["label"]:
            continue
        ch = by_id[r["chunk_id"]]
        if (ch["title"], ch["sentence_id"]) in gold[r["query_id"]]:
            supporting += 1
        else:
            answer_only += 1
    assert supporting + answer_only == 1235
    assert answer_only == 393 and supporting == 842


def test_every_label_is_explained_by_the_v0_rule(labeled, chunks, candidates, examples):
    by_id = {c["chunk_id"]: c for c in chunks}
    gold = {c["query_id"]: {tuple(x) for x in c["gold_supporting"]} for c in candidates}
    ans = {e["id"]: e["answer"] for e in examples}
    for r in labeled:
        ch = by_id[r["chunk_id"]]
        expected = int(ans[r["query_id"]].casefold() in ch["text"].casefold()
                       or (ch["title"], ch["sentence_id"]) in gold[r["query_id"]])
        assert r["label"] == expected


# ---- split sizes / disjointness --------------------------------------------
def test_split_sizes(splits):
    assert {k: len(v) for k, v in splits.items()} == {"train": 350, "validation": 75, "test": 75}


def test_splits_disjoint_and_cover_all_queries(splits, examples):
    tr, va, te = (set(splits[k]) for k in ("train", "validation", "test"))
    assert not (tr & te) and not (tr & va) and not (va & te)
    assert tr | va | te == {e["id"] for e in examples}
    assert all(len(splits[k]) == len(set(splits[k])) for k in splits)


def test_committed_splits_match_split_queries(splits, labeled):
    regenerated = p.split_queries([r["query_id"] for r in labeled])
    assert {k: sorted(v) for k, v in regenerated.items()} == {k: sorted(v) for k, v in splits.items()}


# ---- downstream artifacts ---------------------------------------------------
def test_adaptive_selection_covers_exactly_the_test_queries(adaptive_selection, splits, candidates):
    assert set(adaptive_selection) == set(splits["test"])
    pool = {c["query_id"]: {x["chunk_id"] for x in c["candidates"]} for c in candidates}
    for qid, sel in adaptive_selection.items():
        assert len(set(sel)) == len(sel)
        assert set(sel) <= pool[qid]
        assert 6 <= len(sel) <= N_CAND


def test_adaptive_selection_size_stats(adaptive_selection):
    sizes = [len(v) for v in adaptive_selection.values()]
    assert (min(sizes), max(sizes)) == (6, 9)
    assert sum(sizes) / len(sizes) == pytest.approx(6.4667, abs=1e-3)


def test_utility_metrics_consistent_with_validation_split(utility_metrics, labeled, splits):
    val = set(splits["validation"])
    rows = [r for r in labeled if r["query_id"] in val]
    rep = utility_metrics["validation_report"]
    assert rep["1"]["support"] == sum(r["label"] for r in rows) == 155
    assert rep["0"]["support"] == len(rows) - 155 == 970
    assert utility_metrics["validation_auc"] == pytest.approx(0.8338, abs=1e-4)


def test_known_missing_artifacts_are_still_missing():
    """Tripwire documenting roadmap R1/R2. Delete/adjust when they are restored."""
    from conftest import ARTIFACTS
    assert not (ARTIFACTS / "hotpot.faiss").exists()
    assert not (ARTIFACTS / "generation_results.json").exists()
    assert not (ARTIFACTS / "comparison.csv").exists()
