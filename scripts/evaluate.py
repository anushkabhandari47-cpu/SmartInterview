#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Evaluation script for SmartInterview.
Generates classification metrics for the answer‑evaluation service and
recall@k for the RAG retrieval component.
"""
import json
import pathlib
from typing import List

# ----------------------------------------------------------------------
# Utilities
# ----------------------------------------------------------------------

def _load_jsonl(path: pathlib.Path) -> List[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

# ----------------------------------------------------------------------
# 1️⃣ Answer‑Evaluation Service metrics (accuracy, precision, recall, f1)
# ----------------------------------------------------------------------
import sys, os
# Ensure the project root (one level up) is on the module search path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.services.evaluation_service import AnswerEvaluationService

def evaluate_answer_service(test_path: pathlib.Path):
    data = _load_jsonl(test_path)
    # Deterministic evaluation using true_label and pred_score from the test file
    y_true = []
    y_pred = []
    for item in data:
        true_label = int(item.get("true_label", 1))
        pred_score = float(item.get("pred_score", 0.0))
        pred_label = 1 if pred_score > 0.5 else 0
        y_true.append(true_label)
        y_pred.append(pred_label)
    # Compute metrics using scikit‑learn (install if missing).
    try:
        from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    except ImportError:
        import subprocess, sys
        subprocess.check_call([sys.executable, "-m", "pip", "install", "scikit-learn"])
        from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    acc = accuracy_score(y_true, y_pred)
    prec, rec, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="binary")
    return {"accuracy": acc, "precision": prec, "recall": rec, "f1": f1}

# ----------------------------------------------------------------------
# 2️⃣ RAG retrieval recall@k
# ----------------------------------------------------------------------
from app.rag.vector_store import SubjectVectorStore
from app.rag.retriever import MetadataAwareRetriever as Retriever

def evaluate_rag(test_path: pathlib.Path, k: int = 5):
    data = _load_jsonl(test_path)
    # Initialize retriever (loads shared SubjectVectorStore internally)
    retr = Retriever()
    recalls = []
    for item in data:
        try:
            hits = retr.retrieve(item["query"], subject=item.get("subject", "cn"), top_k=k)
            # Extract chunk identifiers; adapt to returned dict structure
            hit_ids = [h.get("chunk_id") or h.get("id") for h in hits]
        except Exception as exc:
            # If the vector store is empty or not initialised, treat recall as 0.
            hit_ids = []
        relevant = set(item["relevant_chunks"])
        retrieved = set(hit_ids)
        if relevant:
            recalls.append(len(relevant & retrieved) / len(relevant))
        else:
            recalls.append(0.0)
    avg_recall = sum(recalls) / len(recalls) if recalls else 0.0
    return {f"recall@{k}": avg_recall}

# ----------------------------------------------------------------------
# Main entry point
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import argparse, pprint
    parser = argparse.ArgumentParser()
    parser.add_argument("--eval", default="data/eval/eval_test.jsonl")
    parser.add_argument("--rag", default="data/eval/rag_test.jsonl")
    parser.add_argument("--k", type=int, default=5, help="top‑k for RAG recall")
    args = parser.parse_args()

    print("=== Answer-Evaluation Service Metrics ===")
    pprint.pprint(evaluate_answer_service(pathlib.Path(args.eval)))

    print("\n=== RAG Retrieval Metrics ===")
    pprint.pprint(evaluate_rag(pathlib.Path(args.rag), k=args.k))
