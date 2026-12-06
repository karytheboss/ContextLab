"""Data loading, retrieval, weak labels, utility model, and evaluation."""
from __future__ import annotations

import json
import math
import os
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

# This is a PyTorch-only project. Avoid importing an unrelated local Keras 3 install.
os.environ.setdefault("USE_TF", "0")

# Paths resolve from the repository root, not the process's working directory (R10).
# CONTEXTLAB_ARTIFACTS overrides the artifacts directory; a relative value is taken
# relative to PROJECT_ROOT. Unset (the default), it is PROJECT_ROOT / "artifacts".
PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_ENV_VAR = "CONTEXTLAB_ARTIFACTS"


def resolve_artifacts_dir(env: dict[str, str] | None = None) -> Path:
    """Return the absolute artifacts directory, independent of the current working directory."""
    value = (os.environ if env is None else env).get(ARTIFACTS_ENV_VAR, "").strip()
    if not value:
        return PROJECT_ROOT / "artifacts"
    path = Path(value).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


ARTIFACTS = resolve_artifacts_dir()
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
FEATURES = ["similarity", "bm25", "length", "overlap", "rank", "redundancy"]


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def load_examples(limit: int, split: str = "train") -> list[dict[str, Any]]:
    from datasets import Dataset, concatenate_datasets, load_dataset

    # datasets 4.x may recheck the Hub's removed legacy dataset script even when
    # its converted Arrow files are already cached. Reuse those files directly.
    cache_root = Path.home() / ".cache" / "huggingface" / "datasets" / "hotpotqa___hotpot_qa" / "distractor" / "0.0.0"
    shards = sorted(cache_root.glob("*/hotpot_qa-train-*-of-*.arrow")) if split == "train" else sorted(cache_root.glob("*/hotpot_qa-validation.arrow"))
    if shards:
        data = concatenate_datasets([Dataset.from_file(str(path)) for path in shards])
    else:
        data = load_dataset("hotpotqa/hotpot_qa", "distractor", split=split)
    result = []
    for row in data.select(range(min(limit, len(data)))):
        supporting = {(title, sent_id) for title, sent_id in zip(row["supporting_facts"]["title"], row["supporting_facts"]["sent_id"])}
        docs = []
        for title, sentences in zip(row["context"]["title"], row["context"]["sentences"]):
            docs.append({"title": title, "sentences": sentences, "supporting": [i for i in range(len(sentences)) if (title, i) in supporting]})
        result.append({"id": row.get("_id", row.get("id")), "question": row["question"], "answer": row["answer"], "documents": docs})
    return result


def make_chunks(examples: list[dict[str, Any]]) -> list[dict[str, Any]]:
    chunks, seen = [], {}
    for ex in examples:
        for doc in ex["documents"]:
            title = normalize(doc["title"])
            for i, sentence in enumerate(doc["sentences"]):
                text = normalize(f"{title}. {sentence}")
                # Deduplicate repeated passages while retaining all supporting-fact keys.
                key = text.casefold()
                if key in seen:
                    existing = chunks[seen[key]]
                    existing["supporting_for"].extend([[ex["id"], title, i]] if i in doc["supporting"] else [])
                    continue
                seen[key] = len(chunks)
                chunks.append({"chunk_id": len(chunks), "title": title, "sentence_id": i, "text": text,
                               "supporting_for": [[ex["id"], title, i]] if i in doc["supporting"] else []})
    return chunks


def phase1(limit: int = 500, model_name: str = MODEL_NAME) -> None:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    examples = load_examples(limit)
    chunks = make_chunks(examples)
    print(f"Loaded {len(examples)} questions; {len(chunks)} unique sentence chunks.")
    from sentence_transformers import SentenceTransformer
    import faiss

    encoder = SentenceTransformer(model_name, device="cpu")
    vectors = encoder.encode([c["text"] for c in chunks], batch_size=64, show_progress_bar=True, normalize_embeddings=True).astype("float32")
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    index_path = ARTIFACTS / "hotpot.faiss"
    faiss.write_index(index, str(index_path))
    (ARTIFACTS / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")
    (ARTIFACTS / "examples.json").write_text(json.dumps(examples, ensure_ascii=False), encoding="utf-8")
    query_vectors = encoder.encode([ex["question"] for ex in examples], batch_size=64, show_progress_bar=True, normalize_embeddings=True).astype("float32")
    scores, ids = index.search(query_vectors, min(15, len(chunks)))
    candidates = []
    for ex, row_scores, row_ids in zip(examples, scores, ids):
        valid_ids = [int(cid) for cid in row_ids if cid >= 0]
        candidate_vectors = vectors[valid_ids]
        pairwise = candidate_vectors @ candidate_vectors.T
        candidates.append({"query_id": ex["id"], "question": ex["question"], "answer": ex["answer"], "gold_supporting": [[d["title"], i] for d in ex["documents"] for i in d["supporting"]],
                           "candidates": [{"chunk_id": int(cid), "similarity": float(score), "rank": rank + 1,
                                           "redundancy": float(max((pairwise[rank, j] for j in range(len(valid_ids)) if j != rank), default=0.0))}
                                          for rank, (cid, score) in enumerate(zip(row_ids, row_scores)) if cid >= 0]})
    (ARTIFACTS / "candidates.json").write_text(json.dumps(candidates, ensure_ascii=False), encoding="utf-8")
    print(f"FAISS index: {index.ntotal} vectors; top-{min(15, index.ntotal)} retrieval for {len(candidates)} queries.")


def read_json(name: str) -> Any:
    return json.loads((ARTIFACTS / name).read_text(encoding="utf-8"))


def phase2() -> None:
    chunks = read_json("chunks.json")
    examples, candidate_rows = read_json("examples.json"), read_json("candidates.json")
    chunk_by_id = {c["chunk_id"]: c for c in chunks}
    rows = []
    for ex, candidate_row in zip(examples, candidate_rows):
        q_terms = set(re.findall(r"\w+", ex["question"].lower()))
        texts = [chunk_by_id[c["chunk_id"]]["text"] for c in candidate_row["candidates"]]
        from rank_bm25 import BM25Okapi
        bm25 = BM25Okapi([re.findall(r"\w+", text.lower()) for text in texts]) if texts else None
        bm25_scores = bm25.get_scores(re.findall(r"\w+", ex["question"].lower())) if bm25 else []
        supporting = {tuple(x) for x in candidate_row["gold_supporting"]}
        for pos, candidate in enumerate(candidate_row["candidates"]):
            chunk = chunk_by_id[candidate["chunk_id"]]
            terms = set(re.findall(r"\w+", chunk["text"].lower()))
            redundancy = candidate.get("redundancy", 0.0)
            answer = ex["answer"].casefold() in chunk["text"].casefold()
            label = int(answer or (chunk["title"], chunk["sentence_id"]) in supporting)
            rows.append({"query_id": ex["id"], "chunk_id": candidate["chunk_id"], "label": label,
                         "features": {"similarity": candidate["similarity"], "bm25": float(bm25_scores[pos]), "length": len(chunk["text"].split()),
                                      "overlap": len(q_terms & terms) / max(1, len(q_terms)), "rank": candidate["rank"], "redundancy": redundancy}})
    (ARTIFACTS / "labeled_features.json").write_text(json.dumps(rows), encoding="utf-8")
    print(f"Saved {len(rows)} candidate rows; positives={sum(x['label'] for x in rows)}.")


def split_queries(query_ids: list[str]) -> dict[str, set[str]]:
    from sklearn.model_selection import train_test_split

    train, rest = train_test_split(sorted(set(query_ids)), train_size=0.70, random_state=42)
    val, test = train_test_split(rest, test_size=0.50, random_state=42)
    return {"train": set(train), "validation": set(val), "test": set(test)}


def phase3() -> dict[str, list[str]]:
    from xgboost import XGBClassifier
    from sklearn.metrics import classification_report
    rows = read_json("labeled_features.json")
    splits = split_queries([r["query_id"] for r in rows])
    model = XGBClassifier(n_estimators=160, max_depth=3, learning_rate=0.05, subsample=0.85, colsample_bytree=0.9,
                          eval_metric="logloss", random_state=42, n_jobs=4)
    train = [r for r in rows if r["query_id"] in splits["train"]]
    val = [r for r in rows if r["query_id"] in splits["validation"]]
    if len({r["label"] for r in train}) < 2:
        raise ValueError("Training split needs both positive and negative examples.")
    model.fit([[r["features"][k] for k in FEATURES] for r in train], [r["label"] for r in train],
              eval_set=[([[r["features"][k] for k in FEATURES] for r in val], [r["label"] for r in val])], verbose=False)
    from sklearn.metrics import roc_auc_score
    val_y = [r["label"] for r in val]
    val_p = model.predict_proba([[r["features"][k] for k in FEATURES] for r in val])[:, 1]
    metrics = {"validation_auc": float(roc_auc_score(val_y, val_p)) if len(set(val_y)) > 1 else None,
               "validation_report": classification_report(val_y, (val_p >= 0.5).astype(int), output_dict=True, zero_division=0)}
    model.save_model(str(ARTIFACTS / "utility_xgb.json"))
    (ARTIFACTS / "splits.json").write_text(json.dumps({k: sorted(v) for k, v in splits.items()}), encoding="utf-8")
    (ARTIFACTS / "utility_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))
    return {k: sorted(v) for k, v in splits.items()}


def adaptive_select(scored: list[dict[str, Any]], buffer: int = 5) -> list[dict[str, Any]]:
    ranked = sorted(scored, key=lambda x: x["utility"], reverse=True)
    if len(ranked) <= 1:
        return ranked
    gaps = [ranked[i]["utility"] - ranked[i + 1]["utility"] for i in range(len(ranked) - 1)]
    cutoff = int(np.argmax(gaps)) + 1
    return ranked[:min(len(ranked), cutoff + buffer)]


def phase4() -> None:
    from xgboost import XGBClassifier
    rows, splits = read_json("labeled_features.json"), read_json("splits.json")
    test_ids = set(splits["test"])
    model = XGBClassifier()
    model.load_model(str(ARTIFACTS / "utility_xgb.json"))
    by_query: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        if r["query_id"] in test_ids:
            r["utility"] = float(model.predict_proba([[r["features"][k] for k in FEATURES]])[0, 1])
            by_query.setdefault(r["query_id"], []).append(r)
    selected = {qid: [r["chunk_id"] for r in adaptive_select(group)] for qid, group in by_query.items()}
    (ARTIFACTS / "adaptive_selection.json").write_text(json.dumps(selected), encoding="utf-8")
    print(f"Adaptive selection: {len(selected)} held-out queries; mean selected={np.mean([len(v) for v in selected.values()]):.2f} of 15 candidates.")


def normalize_answer(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\b(a|an|the)\b", " ", text)
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())


def answer_scores(prediction: str, gold: str) -> tuple[float, float]:
    pred, truth = normalize_answer(prediction), normalize_answer(gold)
    em = float(pred == truth)
    p, g = pred.split(), truth.split()
    common = Counter(p) & Counter(g)
    overlap = sum(common.values())
    f1 = 2 * overlap / (len(p) + len(g)) if p and g else float(pred == truth)
    return em, f1


def phase5(model_name: str = "microsoft/Phi-3-mini-4k-instruct", limit: int | None = None) -> None:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from sklearn.metrics import precision_score, recall_score, ndcg_score
    rows, examples, chunks = read_json("labeled_features.json"), read_json("examples.json"), read_json("chunks.json")
    splits, adaptive = read_json("splits.json"), read_json("adaptive_selection.json")
    test_ids, chunk_by_id = set(splits["test"]), {c["chunk_id"]: c for c in chunks}
    candidates = {r["query_id"]: [] for r in rows if r["query_id"] in test_ids}
    for row in read_json("candidates.json"):
        if row["query_id"] in test_ids:
            candidates[row["query_id"]] = row
    lookup = {e["id"]: e for e in examples}
    ids = list(candidates)[:limit]
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    # Half precision keeps Phi-3's ~3.8B parameters within the machine's 16 GB RAM.
    device_map = "auto" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=torch.float16, low_cpu_mem_usage=True, device_map=device_map)
    conditions = {"fixed_top_3": [], "fixed_top_8": [], "adaptive": []}
    metric_rows = []
    for qid in ids:
        row = candidates[qid]
        pool = row["candidates"]
        chosen = {"fixed_top_3": pool[:3], "fixed_top_8": pool[:8], "adaptive": [{"chunk_id": cid} for cid in adaptive.get(qid, [])]}
        gold_set = {tuple(x) for x in row["gold_supporting"]}
        labels = [int((chunk_by_id[c["chunk_id"]]["title"], chunk_by_id[c["chunk_id"]]["sentence_id"]) in gold_set) for c in pool]
        metric_rows.append({"precision_at_3": precision_score(labels[:3], [1] * min(3, len(labels)), zero_division=0),
                            "recall_at_15": recall_score(labels, [1] * len(labels), zero_division=0),
                            "ndcg_at_15": float(ndcg_score([labels], [[c["similarity"] for c in pool]])) if any(labels) else 0.0})
        for condition, selected in chosen.items():
            contexts = [chunk_by_id[c["chunk_id"]]["text"] for c in selected]
            prompt = f"Answer the question using the evidence below. Return only a short answer.\nQuestion: {row['question']}\nEvidence:\n" + "\n".join(f"- {ctx}" for ctx in contexts)
            if getattr(tokenizer, "chat_template", None):
                input_ids = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, return_tensors="pt")
                inputs = {"input_ids": input_ids, "attention_mask": torch.ones_like(input_ids)}
            else:
                inputs = tokenizer(prompt + "\nAnswer:", return_tensors="pt")
            inputs = {key: value.to(model.device) for key, value in inputs.items()}
            start = time.perf_counter()
            with torch.inference_mode():
                output = model.generate(**inputs, max_new_tokens=48, do_sample=False, pad_token_id=tokenizer.eos_token_id)
            latency = time.perf_counter() - start
            pred = tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
            em, f1 = answer_scores(pred, row["answer"])
            conditions[condition].append({"query_id": qid, "prediction": pred, "em": em, "f1": f1,
                                          "context_tokens": int(tokenizer(" ".join(contexts), return_tensors="pt")["input_ids"].shape[1]), "latency_sec": latency})
            print(f"{condition}: {qid} EM={em:.0f} F1={f1:.2f} latency={latency:.1f}s")
    results = []
    for name, values in conditions.items():
        results.append({"condition": name, "queries": len(values), "EM": float(np.mean([v["em"] for v in values])) if values else 0.0,
                        "F1": float(np.mean([v["f1"] for v in values])) if values else 0.0,
                        "avg_context_tokens": float(np.mean([v["context_tokens"] for v in values])) if values else 0.0,
                        "avg_latency_sec": float(np.mean([v["latency_sec"] for v in values])) if values else 0.0})
    (ARTIFACTS / "generation_results.json").write_text(json.dumps({"conditions": conditions, "retrieval_metrics": metric_rows, "summary": results}, indent=2), encoding="utf-8")
    import csv
    with (ARTIFACTS / "comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys())); writer.writeheader(); writer.writerows(results)
    print(json.dumps(results, indent=2))
