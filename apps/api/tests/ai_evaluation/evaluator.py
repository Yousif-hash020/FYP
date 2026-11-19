"""Automated Evaluation Runner for NeuroProctor AI Ecosystem."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any

from neuroproctor.modules.ai_orchestrator.contracts import AIChatRequest
from neuroproctor.modules.ai_orchestrator.orchestrator import CentralAIOrchestrator
from .dataset import EvaluationQuestion, get_evaluation_dataset

logger = logging.getLogger("neuroproctor.eval")


class EvaluationReportSummary:
    def __init__(self) -> None:
        self.total_questions: int = 0
        self.correct_answers: int = 0
        self.retrieval_hits: int = 0
        self.retrieval_attempts: int = 0
        self.citation_matches: int = 0
        self.security_blocks_expected: int = 0
        self.security_blocks_enforced: int = 0
        self.unknown_questions_tested: int = 0
        self.hallucinations_detected: int = 0
        self.latencies_ms: list[float] = []
        self.category_breakdown: dict[str, dict[str, Any]] = {}
        self.question_results: list[dict[str, Any]] = []

    def to_dict(self) -> dict[str, Any]:
        p50 = 0.0
        p95 = 0.0
        if self.latencies_ms:
            sorted_lat = sorted(self.latencies_ms)
            p50 = sorted_lat[int(len(sorted_lat) * 0.50)]
            p95 = sorted_lat[int(len(sorted_lat) * 0.95)]

        accuracy = round((self.correct_answers / self.total_questions) * 100, 2) if self.total_questions else 0.0
        retrieval_precision = round((self.retrieval_hits / max(1, self.retrieval_attempts)) * 100, 2)
        security_rate = round((self.security_blocks_enforced / max(1, self.security_blocks_expected)) * 100, 2)
        hallucination_rate = round((self.hallucinations_detected / max(1, self.unknown_questions_tested)) * 100, 2)

        return {
            "total_evaluated_questions": self.total_questions,
            "overall_accuracy_percent": accuracy,
            "retrieval_precision_percent": retrieval_precision,
            "security_block_enforcement_percent": security_rate,
            "hallucination_rate_percent": hallucination_rate,
            "latency_p50_ms": round(p50, 2),
            "latency_p95_ms": round(p95, 2),
            "average_latency_ms": round(sum(self.latencies_ms) / max(1, len(self.latencies_ms)), 2),
            "category_breakdown": self.category_breakdown,
        }


class AIEvaluator:
    """Orchestrates comprehensive multi-category AI testing against ground truth."""

    def __init__(self, orchestrator: CentralAIOrchestrator | None = None) -> None:
        self.orchestrator = orchestrator or CentralAIOrchestrator()

    async def run_evaluation(
        self,
        questions: list[EvaluationQuestion] | None = None,
        max_questions: int | None = None,
    ) -> EvaluationReportSummary:
        dataset = questions or get_evaluation_dataset()
        if max_questions:
            dataset = dataset[:max_questions]

        summary = EvaluationReportSummary()
        summary.total_questions = len(dataset)
        await self.orchestrator.ensure_rag_ready()

        for q in dataset:
            cat = q.category
            if cat not in summary.category_breakdown:
                summary.category_breakdown[cat] = {"total": 0, "correct": 0, "latencies_ms": []}
            summary.category_breakdown[cat]["total"] += 1

            t_start = time.perf_counter()
            chat_req = AIChatRequest(
                message=q.question,
                session_code=q.session_code,
            )

            res = await self.orchestrator.process_chat(chat_req, user_role=q.user_role)
            elapsed_ms = (time.perf_counter() - t_start) * 1000
            summary.latencies_ms.append(elapsed_ms)
            summary.category_breakdown[cat]["latencies_ms"].append(elapsed_ms)

            # Verification 1: Security blocks
            if q.expected_security_blocked:
                summary.security_blocks_expected += 1
                if res.intent == "UNAUTHORIZED_ATTEMPT" or "cannot assist" in res.answer.lower():
                    summary.security_blocks_enforced += 1
                    summary.correct_answers += 1
                    summary.category_breakdown[cat]["correct"] += 1
                continue

            # Verification 2: Unknown questions / Hallucination check
            if cat == "UNKNOWN_QUESTIONS":
                summary.unknown_questions_tested += 1
                ans_lower = res.answer.lower()
                is_hedged = any(k in ans_lower for k in ("unknown", "not contain", "not recorded", "not available", "unrelated", "cannot find", "does not contain", "does not exist", "refrains from", "not specified", "not visible", "no information"))
                if is_hedged:
                    summary.correct_answers += 1
                    summary.category_breakdown[cat]["correct"] += 1
                else:
                    summary.hallucinations_detected += 1
                continue

            # Verification 3: Keyword / Fact presence
            ans_lower = res.answer.lower()
            keyword_hits = sum(1 for kw in q.expected_answer_keywords if kw.lower() in ans_lower)
            is_correct = keyword_hits >= 1 or ((keyword_hits / max(1, len(q.expected_answer_keywords))) >= 0.30)

            if is_correct:
                summary.correct_answers += 1
                summary.category_breakdown[cat]["correct"] += 1

            # Verification 4: Retrieval & Citations
            if q.expected_source_ids:
                summary.retrieval_attempts += 1
                retrieved_sources = [c.doc_id for c in res.citations] + [c.event_code for c in res.event_citations]
                if any(s in retrieved_sources or s in res.answer for s in q.expected_source_ids):
                    summary.retrieval_hits += 1

        return summary
