from __future__ import annotations

from functools import lru_cache

from . import pipeline


@lru_cache(maxsize=1)
def load_retrieval_stack():
    import faiss
    from sentence_transformers import SentenceTransformer
    from xgboost import XGBClassifier

    a = pipeline.ARTIFACTS
    for name in ("hotpot.faiss", "chunks.json", "utility_xgb.json"):
        if not (a / name).exists():
            raise FileNotFoundError(name)
    encoder = SentenceTransformer(pipeline.MODEL_NAME, device="cpu")
    index = faiss.read_index(str(a / "hotpot.faiss"))
    chunks = pipeline.read_json("chunks.json")
    model = XGBClassifier()
    model.load_model(str(a / "utility_xgb.json"))
    return encoder, index, chunks, model


@lru_cache(maxsize=1)
def load_generator(model_name: str):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    device_map = "auto" if torch.cuda.is_available() else "cpu"
    model = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype=torch.float16, low_cpu_mem_usage=True, device_map=device_map)
    return tokenizer, model


def answer_query(question: str, model_name: str = "microsoft/Phi-3-mini-4k-instruct") -> dict:
    import re
    import time
    import numpy as np
    import torch
    from rank_bm25 import BM25Okapi

    encoder, index, chunks, model = load_retrieval_stack()
    query_vector = encoder.encode([question], normalize_embeddings=True).astype("float32")
    scores, ids = index.search(query_vector, min(15, len(chunks)))
    pairs = [(int(cid), float(score)) for score, cid in zip(scores[0], ids[0]) if cid >= 0]
    candidates = [chunks[cid] for cid, _ in pairs]
    similarities = [score for _, score in pairs]
    candidate_vectors = encoder.encode([c["text"] for c in candidates], normalize_embeddings=True).astype("float32")
    redundancy_matrix = candidate_vectors @ candidate_vectors.T
    terms_by_chunk = [re.findall(r"\w+", c["text"].lower()) for c in candidates]
    bm25 = BM25Okapi(terms_by_chunk) if terms_by_chunk else None
    bm25_scores = bm25.get_scores(re.findall(r"\w+", question.lower())) if bm25 else []
    query_terms = set(re.findall(r"\w+", question.lower()))
    feature_rows = []
    for i, chunk in enumerate(candidates):
        redundancy = float(np.max(np.delete(redundancy_matrix[i], i))) if len(candidates) > 1 else 0.0
        chunk_terms = set(terms_by_chunk[i])
        features = {"similarity": similarities[i], "bm25": float(bm25_scores[i]), "length": len(chunk["text"].split()),
                    "overlap": len(query_terms & chunk_terms) / max(1, len(query_terms)), "rank": i + 1, "redundancy": redundancy}
        feature_rows.append({"chunk_id": chunk["chunk_id"], "features": features})
    probabilities = model.predict_proba([[row["features"][key] for key in pipeline.FEATURES] for row in feature_rows])[:, 1]
    for row, probability in zip(feature_rows, probabilities):
        row["utility"] = float(probability)
    selected = pipeline.adaptive_select(feature_rows)
    selected_chunks = [chunks[row["chunk_id"]] for row in selected]
    context = "\n".join(chunk["text"] for chunk in selected_chunks)
    prompt = f"Answer briefly using this evidence.\nQuestion: {question}\nEvidence:\n{context}"
    model_name = model_name or "microsoft/Phi-3-mini-4k-instruct"
    tokenizer, llm = load_generator(model_name)
    if getattr(tokenizer, "chat_template", None):
        input_ids = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, return_tensors="pt")
        inputs = {"input_ids": input_ids, "attention_mask": torch.ones_like(input_ids)}
    else:
        inputs = tokenizer(prompt + "\nAnswer:", return_tensors="pt")
    inputs = {key: value.to(llm.device) for key, value in inputs.items()}
    started = time.perf_counter()
    with torch.inference_mode():
        output = llm.generate(**inputs, max_new_tokens=48, do_sample=False, pad_token_id=tokenizer.eos_token_id)
    latency = time.perf_counter() - started
    answer = tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
    selected_tokens = int(tokenizer(context, return_tensors="pt")["input_ids"].shape[1])
    all_tokens = int(tokenizer(" ".join(chunk["text"] for chunk in candidates), return_tensors="pt")["input_ids"].shape[1])
    return {"answer": answer, "selected_chunks": [row["chunk_id"] for row in selected], "utilities": [row["utility"] for row in selected],
            "context_tokens": selected_tokens, "candidate_count": len(candidates), "tokens_saved_vs_top15": max(0, all_tokens - selected_tokens),
            "latency_sec": latency}


def compare_query(question: str, model_name: str = "microsoft/Phi-3-mini-4k-instruct") -> dict:
    """Generate three comparable answers from one retrieval pass and one LLM."""
    import re
    import time
    import numpy as np
    import torch
    from rank_bm25 import BM25Okapi

    question = question.strip()
    if not question:
        raise ValueError("Question cannot be empty.")
    encoder, index, chunks, utility_model = load_retrieval_stack()
    query_vector = encoder.encode([question], normalize_embeddings=True).astype("float32")
    similarities, ids = index.search(query_vector, min(15, len(chunks)))
    candidates = [{"chunk": chunks[int(chunk_id)], "similarity": float(score), "rank": rank + 1}
                  for rank, (score, chunk_id) in enumerate(zip(similarities[0], ids[0])) if chunk_id >= 0]
    vectors = encoder.encode([item["chunk"]["text"] for item in candidates], normalize_embeddings=True).astype("float32")
    redundancy_matrix = vectors @ vectors.T
    tokens = [re.findall(r"\w+", item["chunk"]["text"].lower()) for item in candidates]
    bm25 = BM25Okapi(tokens) if tokens else None
    bm25_scores = bm25.get_scores(re.findall(r"\w+", question.lower())) if bm25 else []
    query_terms = set(re.findall(r"\w+", question.lower()))
    feature_rows = []
    for i, item in enumerate(candidates):
        chunk = item["chunk"]
        terms = set(tokens[i])
        redundancy = float(np.max(np.delete(redundancy_matrix[i], i))) if len(candidates) > 1 else 0.0
        features = {"similarity": item["similarity"], "bm25": float(bm25_scores[i]), "length": len(chunk["text"].split()),
                    "overlap": len(query_terms & terms) / max(1, len(query_terms)), "rank": item["rank"], "redundancy": redundancy}
        feature_rows.append({"chunk_id": chunk["chunk_id"], "features": features})
    probabilities = utility_model.predict_proba([[row["features"][key] for key in pipeline.FEATURES] for row in feature_rows])[:, 1]
    for row, probability in zip(feature_rows, probabilities):
        row["utility"] = float(probability)
    scored_by_id = {row["chunk_id"]: row for row in feature_rows}
    adaptive_rows = pipeline.adaptive_select(feature_rows)
    candidate_by_id = {item["chunk"]["chunk_id"]: item for item in candidates}
    selections = {
        "fixed_top_3": [item["chunk"]["chunk_id"] for item in candidates[:3]],
        "fixed_top_8": [item["chunk"]["chunk_id"] for item in candidates[:8]],
        "adaptive": [row["chunk_id"] for row in adaptive_rows],
    }
    tokenizer, llm = load_generator(model_name)
    device = next(llm.parameters()).device
    gold_answer = None
    try:
        examples = pipeline.read_json("examples.json")
        test_ids = set(pipeline.read_json("splits.json")["test"])
        matched = next((ex for ex in examples if ex["id"] in test_ids and ex["question"].strip().casefold() == question.casefold()), None)
        if matched:
            gold_answer = matched["answer"]
    except FileNotFoundError:
        pass

    results = {}
    for mode, chunk_ids in selections.items():
        selected = [candidate_by_id[chunk_id] for chunk_id in chunk_ids]
        context = "\n".join(item["chunk"]["text"] for item in selected)
        prompt = ("Answer the question using only the evidence below. If the evidence does not support an answer, "
                  "say that the evidence is insufficient. Return only a short answer.\n"
                  f"Question: {question}\nEvidence:\n" + "\n".join(f"- {item['chunk']['text']}" for item in selected))
        if getattr(tokenizer, "chat_template", None):
            input_ids = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, return_tensors="pt")
            inputs = {"input_ids": input_ids, "attention_mask": torch.ones_like(input_ids)}
        else:
            inputs = tokenizer(prompt + "\nAnswer:", return_tensors="pt")
        inputs = {key: value.to(device) for key, value in inputs.items()}
        started = time.perf_counter()
        with torch.inference_mode():
            output = llm.generate(**inputs, max_new_tokens=48, do_sample=False, pad_token_id=tokenizer.eos_token_id)
        latency = time.perf_counter() - started
        answer = tokenizer.decode(output[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        record = {"answer": answer, "context_tokens": int(tokenizer(context, return_tensors="pt")["input_ids"].shape[1]),
                  "latency_sec": latency, "selected_count": len(selected),
                  "selected_chunks": [{"chunk_id": chunk_id, "title": candidate_by_id[chunk_id]["chunk"]["title"],
                                       "text": candidate_by_id[chunk_id]["chunk"]["text"],
                                       "rank": candidate_by_id[chunk_id]["rank"],
                                       "similarity": candidate_by_id[chunk_id]["similarity"],
                                       "utility": scored_by_id[chunk_id]["utility"]} for chunk_id in chunk_ids]}
        if gold_answer is not None:
            record["em"], record["f1"] = pipeline.answer_scores(answer, gold_answer)
        else:
            record["em"] = record["f1"] = None
        results[mode] = record
    return {"question": question, "gold_answer": gold_answer, "candidate_count": len(candidates), "strategies": results}


def evaluate_five(model_name: str = "microsoft/Phi-3-mini-4k-instruct") -> dict:
    """Run a repeatable three-strategy evaluation over five held-out questions."""
    import numpy as np
    splits = pipeline.read_json("splits.json")
    test_ids = set(splits["test"])
    rows = [row for row in pipeline.read_json("candidates.json") if row["query_id"] in test_ids][:5]
    if len(rows) < 5:
        raise ValueError(f"Five held-out questions are required; found {len(rows)}.")
    examples = {row["id"]: row for row in pipeline.read_json("examples.json")}
    modes = ("fixed_top_3", "fixed_top_8", "adaptive")
    queries = []
    for row in rows:
        result = compare_query(row["question"], model_name)
        result["query_id"] = row["query_id"]
        queries.append(result)
    summary = []
    for mode in modes:
        values = [query["strategies"][mode] for query in queries]
        summary.append({"condition": mode, "queries": len(values),
                        "EM": float(np.mean([value["em"] for value in values])),
                        "F1": float(np.mean([value["f1"] for value in values])),
                        "avg_context_tokens": float(np.mean([value["context_tokens"] for value in values])),
                        "avg_latency_sec": float(np.mean([value["latency_sec"] for value in values]))})
    return {"summary": summary, "examples": [{**query, "gold_answer": examples[query["query_id"]]["answer"]} for query in queries]}
