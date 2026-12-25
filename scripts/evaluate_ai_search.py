from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
import traceback
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "evaluation" / "ground_truth.json"
DEFAULT_OUTPUT = ROOT / "evaluation" / "runs"
K = 5
METHODS = ("keyword", "semantic", "hybrid")


def calculate_metrics(returned_ids: list[int], relevant_ids: set[int], k: int = K) -> dict:
    if k < 1:
        raise ValueError("k must be positive")
    top_k = returned_ids[:k]
    hits = len(set(top_k) & relevant_ids)
    return {
        "matching_count": hits,
        "precision_at_5": hits / k,
        "recall_at_5": hits / len(relevant_ids) if relevant_ids else 0.0,
        "precision_returned": hits / len(top_k) if top_k else 0.0,
    }


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        if row["status"] == "ok":
            grouped[(row["language"], row["method"])].append(row)
            grouped[("ALL", row["method"])].append(row)

    summary = []
    for (language, method), items in sorted(grouped.items()):
        summary.append(
            {
                "language": language,
                "method": method,
                "evaluated_queries": len(items),
                "mean_precision_at_5": round(
                    statistics.mean(x["precision_at_5"] for x in items), 4
                ),
                "mean_recall_at_5": round(statistics.mean(x["recall_at_5"] for x in items), 4),
                "mean_precision_returned": round(
                    statistics.mean(x["precision_returned"] for x in items), 4
                ),
                "median_latency_ms": round(statistics.median(x["latency_ms"] for x in items), 2),
            }
        )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Cake House: Search quality benchmark")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--repeat", type=int, default=1, help="Run each method N times; report median latency"
    )
    args = parser.parse_args()

    if args.repeat < 1:
        parser.error("--repeat must be >= 1")

    with args.dataset.open("r", encoding="utf-8") as file:
        dataset = json.load(file)
    queries = dataset["queries"]
    if len(queries) != 15:
        print(f"Note: expected 15 queries, found {len(queries)}")

    from app.database import SessionLocal
    from app.services.embedding_model import get_ai_model
    from app.services.search import hybrid_search, keyword_search, semantic_search
    from scripts.catalog import check_evaluation

    with SessionLocal() as check_db:
        check_evaluation(check_db, args.dataset)

    print("Loading multilingual embedding model (excluded from timed requests)...")
    model = get_ai_model()
    model.encode("warm-up search", normalize_embeddings=True)

    db = SessionLocal()
    rows = []
    failures = 0
    try:
        for item in queries:
            query = item["query"]
            relevant = set(item["relevant_product_ids"])
            for method in METHODS:
                print(f"[{item['id']}] {method}: {query}")
                row = {
                    "query_id": item["id"],
                    "language": item["language"],
                    "query": query,
                    "method": method,
                    "relevant_ids": "|".join(str(x) for x in sorted(relevant)),
                    "returned_ids": "",
                    "returned_count": 0,
                    "matching_count": "",
                    "precision_at_5": "",
                    "recall_at_5": "",
                    "precision_returned": "",
                    "latency_ms": "",
                    "status": "ok",
                    "error": "",
                }
                try:
                    samples = []
                    final_ids = []
                    for _ in range(args.repeat):
                        t0 = time.perf_counter()
                        if method == "keyword":
                            products = keyword_search(db, query)[:K]
                            result_ids = [int(p.id) for p in products]
                        elif method == "semantic":
                            result_ids = [p.id for p in semantic_search(db, query)[:K]]
                        else:
                            result_ids = [p.id for p in hybrid_search(db, query, K)]
                        samples.append((time.perf_counter() - t0) * 1000)
                        final_ids = result_ids

                    metric = calculate_metrics(final_ids, relevant)
                    row.update(metric)
                    row["returned_ids"] = "|".join(str(x) for x in final_ids)
                    row["returned_count"] = len(final_ids)
                    row["latency_ms"] = round(statistics.median(samples), 2)
                except Exception as exc:
                    failures += 1
                    row["status"] = "error"
                    row["error"] = f"{type(exc).__name__}: {exc}"
                    db.rollback()
                    print("  ERROR (traceback follows):")
                    traceback.print_exc()
                rows.append(row)
    finally:
        db.close()

    out_dir = args.output.resolve()
    write_csv(
        out_dir / "search_results.csv",
        rows,
        [
            "query_id",
            "language",
            "query",
            "method",
            "relevant_ids",
            "returned_ids",
            "returned_count",
            "matching_count",
            "precision_at_5",
            "recall_at_5",
            "precision_returned",
            "latency_ms",
            "status",
            "error",
        ],
    )
    summaries = summarize(rows)
    write_csv(
        out_dir / "search_summary.csv",
        summaries,
        [
            "language",
            "method",
            "evaluated_queries",
            "mean_precision_at_5",
            "mean_recall_at_5",
            "mean_precision_returned",
            "median_latency_ms",
        ],
    )

    print("\n=== SEARCH QUALITY SUMMARY (provisional relevance labels) ===")
    for item in summaries:
        print(
            f"{item['language']:>3} / {item['method']:<8}: "
            f"P@5={item['mean_precision_at_5']:.3f}, "
            f"R@5={item['mean_recall_at_5']:.3f}, "
            f"median={item['median_latency_ms']:.1f} ms "
            f"(n={item['evaluated_queries']})"
        )
    print(f"\nSaved: {out_dir / 'search_results.csv'}")
    print(f"Saved: {out_dir / 'search_summary.csv'}")
    if failures:
        print(f"WARNING: {failures} search calls failed; fix these before reporting statistics.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
