"""Unit tests for pure functions in adaptive_rag.pipeline (v0 behaviour, not changed)."""
import pytest

from adaptive_rag import pipeline as p


# ---- normalize_answer -------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [
    ("The Eiffel Tower", "eiffel tower"),
    ("  A   cat, an owl & THE dog! ", "cat owl dog"),
    ("", ""),
    ("the", ""),
    ("Hello-World", "hello world"),
])
def test_normalize_answer(raw, expected):
    assert p.normalize_answer(raw) == expected


def test_normalize_answer_quirk_articles_removed_before_punctuation():
    # v0 quirk (not changed): the article regex runs before punctuation is
    # stripped, so the "a" in "U.S.A." is treated as an article and dropped.
    assert p.normalize_answer("U.S.A.") == "u s"


def test_normalize_answer_drops_non_ascii_letters():
    # Documents v0 behaviour: non [a-z0-9 ] characters become spaces.
    assert p.normalize_answer("Café") == "caf"


# ---- answer_scores ----------------------------------------------------------
def test_scores_exact_match():
    assert p.answer_scores("The Beatles", "beatles") == (1.0, 1.0)


def test_scores_partial_overlap_f1_is_token_f1():
    em, f1 = p.answer_scores("red apple pie", "apple tart")
    # overlap=1, |pred|=3 (red apple pie), |gold|=2 -> 2*1/5
    assert em == 0.0 and f1 == pytest.approx(0.4)


def test_scores_no_overlap():
    assert p.answer_scores("cat", "dog") == (0.0, 0.0)


def test_scores_both_empty_after_normalization():
    assert p.answer_scores("the", "A") == (1.0, 1.0)


def test_scores_one_empty():
    assert p.answer_scores("", "dog") == (0.0, 0.0)
    assert p.answer_scores("dog", "") == (0.0, 0.0)


def test_scores_repeated_tokens_use_multiset_overlap():
    em, f1 = p.answer_scores("go go go", "go")
    assert em == 0.0 and f1 == pytest.approx(2 * 1 / 4)


def test_scores_substring_is_not_exact_match():
    # v0 generation outputs full sentences; this is why EM is near zero.
    em, f1 = p.answer_scores("It first aired in 2009.", "2009")
    assert em == 0.0 and 0 < f1 < 1


# ---- adaptive_select --------------------------------------------------------
def _rows(utils):
    return [{"chunk_id": i, "utility": u} for i, u in enumerate(utils)]


def test_adaptive_select_empty_and_single():
    assert p.adaptive_select([]) == []
    assert [r["chunk_id"] for r in p.adaptive_select(_rows([0.3]))] == [0]


def test_adaptive_select_sorted_by_utility_desc():
    out = p.adaptive_select(_rows([0.1, 0.9, 0.5]))
    assert [r["utility"] for r in out] == [0.9, 0.5, 0.1]


def test_adaptive_select_cutoff_plus_buffer_and_cap():
    # 10 items, biggest gap after first item -> cutoff=1 -> keep 1+5=6.
    utils = [0.99] + [0.2 - 0.01 * i for i in range(9)]
    assert len(p.adaptive_select(_rows(utils))) == 6
    # biggest gap after 3rd item -> cutoff=3 -> keep 8.
    utils = [0.95, 0.94, 0.93, 0.3] + [0.29 - 0.01 * i for i in range(6)]
    assert len(p.adaptive_select(_rows(utils))) == 8


def test_adaptive_select_never_exceeds_pool():
    assert len(p.adaptive_select(_rows([0.9, 0.1, 0.05]))) == 3
    assert len(p.adaptive_select(_rows([0.9, 0.1]))) == 2


def test_adaptive_select_minimum_size_is_six_when_pool_allows():
    # v0 property seen in artifacts: cutoff>=1 plus buffer 5 => at least 6.
    for utils in ([0.5] * 15, [0.9] + [0.1] * 14, list(range(15, 0, -1))):
        assert len(p.adaptive_select(_rows([float(u) for u in utils]))) >= 6


def test_adaptive_select_tie_gaps_pick_first_largest():
    # equal gaps -> argmax picks the first -> cutoff=1 -> 6 of 8
    assert len(p.adaptive_select(_rows([8, 7, 6, 5, 4, 3, 2, 1]))) == 6


def test_adaptive_select_buffer_parameter():
    assert len(p.adaptive_select(_rows([0.9] + [0.1] * 9), buffer=2)) == 3


# ---- split_queries ----------------------------------------------------------
def test_split_sizes_and_disjoint():
    ids = [f"q{i:03d}" for i in range(500)]
    s = p.split_queries(ids)
    assert (len(s["train"]), len(s["validation"]), len(s["test"])) == (350, 75, 75)
    assert not (s["train"] & s["validation"] or s["train"] & s["test"] or s["validation"] & s["test"])
    assert s["train"] | s["validation"] | s["test"] == set(ids)


def test_split_deterministic_and_order_and_duplicate_invariant():
    ids = [f"q{i:03d}" for i in range(100)]
    a = p.split_queries(ids)
    assert a == p.split_queries(list(reversed(ids)))
    assert a == p.split_queries(ids + ids[:10])


# ---- make_chunks ------------------------------------------------------------
def _ex(eid, docs):
    return {"id": eid, "question": "q", "answer": "a", "documents": docs}


def test_make_chunks_basic_fields_and_normalization():
    ex = [_ex("e1", [{"title": " Foo  Bar ", "sentences": ["Hello   world.", "Second."], "supporting": [1]}])]
    c = p.make_chunks(ex)
    assert [x["chunk_id"] for x in c] == [0, 1]
    assert c[0]["text"] == "Foo Bar. Hello world."
    assert c[0]["title"] == "Foo Bar" and c[0]["sentence_id"] == 0
    assert c[0]["supporting_for"] == [] and c[1]["supporting_for"] == [["e1", "Foo Bar", 1]]


def test_make_chunks_dedup_across_examples_keeps_supporting_keys():
    doc = {"title": "T", "sentences": ["Same sentence."], "supporting": [0]}
    c = p.make_chunks([_ex("e1", [doc]), _ex("e2", [dict(doc)])])
    assert len(c) == 1
    assert c[0]["supporting_for"] == [["e1", "T", 0], ["e2", "T", 0]]


def test_make_chunks_dedup_is_case_insensitive():
    c = p.make_chunks([_ex("e1", [{"title": "T", "sentences": ["Hello."], "supporting": []}]),
                       _ex("e2", [{"title": "t", "sentences": ["HELLO."], "supporting": []}])])
    assert len(c) == 1


def test_make_chunks_dedup_non_supporting_duplicate_adds_nothing():
    a = {"title": "T", "sentences": ["S."], "supporting": [0]}
    b = {"title": "T", "sentences": ["S."], "supporting": []}
    c = p.make_chunks([_ex("e1", [a]), _ex("e2", [b])])
    assert c[0]["supporting_for"] == [["e1", "T", 0]]


def test_make_chunks_empty():
    assert p.make_chunks([]) == []
