"""Standalone evaluation benchmark runner generating JSON results artifact."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Add apps/api/src to sys.path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "apps" / "api" / "src"))
sys.path.insert(0, str(root / "apps" / "api"))

from tests.ai_evaluation.dataset import get_evaluation_dataset
from tests.ai_evaluation.evaluator import AIEvaluator


async def main() -> None:
    print("=" * 60)
    print("NEUROPROCTOR AI ECOSYSTEM - 100+ BENCHMARK EVALUATION")
    print("=" * 60)

    evaluator = AIEvaluator()
    dataset = get_evaluation_dataset()
    print(f"Loaded {len(dataset)} evaluation questions across 7 categories.")

    summary = await evaluator.run_evaluation(dataset)
    results = summary.to_dict()

    print("\nBENCHMARK RESULTS:")
    print(f"- Total Evaluated: {results['total_evaluated_questions']}")
    print(f"- Overall Accuracy: {results['overall_accuracy_percent']}%")
    print(f"- Retrieval Precision: {results['retrieval_precision_percent']}%")
    print(f"- Security Block Enforcement: {results['security_block_enforcement_percent']}%")
    print(f"- Hallucination Rate: {results['hallucination_rate_percent']}%")
    print(f"- Latency p50: {results['latency_p50_ms']} ms")
    print(f"- Latency p95: {results['latency_p95_ms']} ms")
    print(f"- Average Latency: {results['average_latency_ms']} ms")

    print("\nCATEGORY BREAKDOWN:")
    for cat, data in results["category_breakdown"].items():
        total = data["total"]
        corr = data["correct"]
        pct = round((corr / max(1, total)) * 100, 1)
        avg_lat = round(sum(data["latencies_ms"]) / max(1, len(data["latencies_ms"])), 1)
        print(f"  * {cat:25s}: {corr:2d}/{total:2d} ({pct:5.1f}%) | Avg Latency: {avg_lat:6.1f}ms")

    # Save artifact
    out_dir = root / "artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "ai_evaluation_results.json"
    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nArtifact saved to: {out_file}")


if __name__ == "__main__":
    asyncio.run(main())
