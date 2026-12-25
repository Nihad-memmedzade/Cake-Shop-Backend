import csv
import statistics
import time
from collections import defaultdict
from pathlib import Path

from app.database import SessionLocal
from app.services.search import (
    hybrid_search,
    keyword_search,
    semantic_search,
)
from app.services.search_utils import normalize_query

TOP_K = 5
REPEATS = 3
OUTPUT_DIR = Path("evaluation") / "runs"

VALIDATION_CASES = [
    ("en", "red velvet cake", {3}),
    ("en", "strawberry cream cake", {2}),
    ("en", "lemon blueberry cake", {11}),
    ("az", "limonlu tort", {8, 11}),
    ("az", "çiyələkli tort", {2}),
    ("az", "vanilli ad günü tortu", {4}),
    ("pl", "tort borówkowy", {6, 11}),
    ("pl", "sernik karmelowy", {5}),
    ("pl", "tort Red Velvet", {3}),
]
METHODS = ("keyword", "semantic", "hybrid")


def search(db, method, query):
    if method == "keyword":
        return keyword_search(db, query)[:TOP_K]
    if method == "semantic":
        return semantic_search(db, query)[:TOP_K]
    if method == "hybrid":
        return hybrid_search(db, query, TOP_K)
    raise ValueError(f"Unknown method: {method}")


def evaluate(db):
    print("Warming up multilingual model and database...")
    semantic_search(db, "birthday cake")

    records = []
    for language, raw_query, relevant_ids in VALIDATION_CASES:
        query = normalize_query(raw_query)
        for method in METHODS:
            timings_ms = []
            results = None
            for _ in range(REPEATS):
                start = time.perf_counter()
                results = search(db, method, query)
                timings_ms.append((time.perf_counter() - start) * 1000)

            ranked_ids = [product.id for product in results]
            hits = set(ranked_ids) & relevant_ids
            row = {
                "language": language,
                "query": query,
                "method": method,
                "relevant_ids": ",".join(map(str, sorted(relevant_ids))),
                "returned_ids": ",".join(map(str, ranked_ids)),
                "returned_count": len(ranked_ids),
                "relevant_found": len(hits),
                "precision_at_5": round(len(hits) / TOP_K, 4),
                "recall_at_5": round(len(hits) / len(relevant_ids), 4),
                "top_1_relevant": int(bool(ranked_ids) and ranked_ids[0] in relevant_ids),
                "median_internal_ms": round(statistics.median(timings_ms), 2),
                "status": "ok",
            }
            records.append(row)
            print(
                f"{language:2} | {method:8} | {query:25} | "
                f"P@5={row['precision_at_5']:.2f} "
                f"R@5={row['recall_at_5']:.2f} "
                f"IDs={row['returned_ids']}"
            )
    return records


def summarize(records):
    grouped = defaultdict(list)
    for row in records:
        grouped[(row["language"], row["method"])].append(row)
        grouped[("ALL", row["method"])].append(row)

    summary = []
    for (language, method), rows in sorted(grouped.items()):
        summary.append(
            {
                "language": language,
                "method": method,
                "query_count": len(rows),
                "mean_precision_at_5": round(statistics.mean(r["precision_at_5"] for r in rows), 4),
                "mean_recall_at_5": round(statistics.mean(r["recall_at_5"] for r in rows), 4),
                "top_1_accuracy": round(statistics.mean(r["top_1_relevant"] for r in rows), 4),
                "median_internal_ms": round(
                    statistics.median(r["median_internal_ms"] for r in rows), 2
                ),
            }
        )
    return summary


def save_csv(path, records):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    print(f"Validation: {len(VALIDATION_CASES)} new queries × {len(METHODS)} methods")
    print("This script only READS the database. Ground-truth labels are fixed.\n")
    with SessionLocal() as db:
        from scripts.catalog import check_evaluation

        check_evaluation(db)
        records = evaluate(db)

    summary = summarize(records)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    details_path = OUTPUT_DIR / "validation9_results.csv"
    summary_path = OUTPUT_DIR / "validation9_summary.csv"
    save_csv(details_path, records)
    save_csv(summary_path, summary)

    print("\nOverall validation metrics (9 new queries):")
    for row in summary:
        if row["language"] == "ALL":
            print(
                f"  {row['method']:8} "
                f"P@5={row['mean_precision_at_5']:.3f} "
                f"R@5={row['mean_recall_at_5']:.3f} "
                f"Top1={row['top_1_accuracy']:.3f} "
                f"median={row['median_internal_ms']:.2f}ms"
            )
    print(f"\nSaved: {details_path}\nSaved: {summary_path}")
    print("Note: latency is internal Python/DB time, NOT HTTP response time.")


if __name__ == "__main__":
    main()
