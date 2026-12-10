"""Core repository for evidence-grounded session intelligence and verifiable Q&A."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.intelligence.contracts import (
    EvidenceCitation,
    GenerateSummaryRequest,
    QuestionAnsweringRequest,
    QuestionAnsweringResponse,
    SessionSummarySection,
    SessionSummaryView,
)
from neuroproctor.modules.intelligence.models import (
    QuestionAnsweringAuditRow,
    SessionSummaryCacheRow,
)
from neuroproctor.modules.intelligence.ports import (
    AppealsSessionAccessPort,
    AttemptSessionAccessPort,
    IncidentSessionAccessPort,
)


def now() -> datetime:
    return datetime.now(UTC)


class IntelligenceRepository:
    """Orchestrates deterministic grounded session summaries, cache lifecycle, and Q&A."""

    def __init__(
        self,
        access: AuthorizationRepository,
        attempt_access: AttemptSessionAccessPort,
        incident_access: IncidentSessionAccessPort,
        appeals_access: AppealsSessionAccessPort,
    ) -> None:
        self.access = access
        self._attempt_access = attempt_access
        self._incident_access = incident_access
        self._appeals_access = appeals_access

    async def generate_or_get_summary(
        self, current: UserSession, attempt_id: UUID, req: GenerateSummaryRequest
    ) -> SessionSummaryView:
        async with self.access.transaction(current) as tx:
            authorized, role_scope = await self._attempt_access.is_actor_authorized(
                tx, attempt_id, tx.principal.id
            )
            if not authorized:
                raise ApiError(
                    "FORBIDDEN", "Not authorized to access summary for this attempt", 403
                )

            att = await self._attempt_access.get_attempt_context(tx, attempt_id)
            if att is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Attempt not found", 404)

            continuity = await self._attempt_access.get_continuity_facts(tx, attempt_id)
            incidents = await self._incident_access.get_incident_facts(tx, attempt_id)
            inc_ids = [inc.incident_id for inc in incidents]
            decisions = await self._appeals_access.get_decision_facts(tx, inc_ids)
            await self._appeals_access.get_counterevidence_facts(tx, inc_ids)
            appeals = await self._appeals_access.get_appeal_facts(tx, inc_ids)

            # Compute SHA-256 fingerprint over all ground-truth facts for cache validity
            fact_tokens = [
                str(att.attempt_status),
                f"{att.duration_seconds:.1f}",
                str(len(continuity)),
                str([(inc.category, inc.status) for inc in incidents]),
                str([(d.decision, d.rationale) for d in decisions]),
                str([(a.status, a.grounds) for a in appeals]),
            ]
            cache_hash = hashlib.sha256("::".join(fact_tokens).encode("utf-8")).hexdigest()

            # Check cache
            cached = await tx.session.scalar(
                select(SessionSummaryCacheRow).where(
                    SessionSummaryCacheRow.institution_id == tx.principal.institution_id,
                    SessionSummaryCacheRow.attempt_id == attempt_id,
                )
            )

            if (
                not req.force_regenerate
                and cached
                and not cached.is_invalidated
                and cached.cache_hash == cache_hash
            ):
                return SessionSummaryView.model_validate(cached.summary_payload)

            # Build deterministic templated summary ($0 CPU baseline, zero hallucinations)
            gap_count = sum(1 for c in continuity if c.event_type == "DISCONNECTED")
            conn_status = (
                "STABLE" if gap_count == 0 else f"INTERMITTENT ({gap_count} disconnections)"
            )
            confirmed_count = sum(
                1 for d in decisions if d.decision in {"CONFIRM_ANOMALY", "CONFIRMED"}
            )
            overturned_count = sum(1 for a in appeals if a.status == "OVERTURNED")

            # Section 1: Attempt Timeline & State
            s1_citations = [
                EvidenceCitation(
                    source_domain="ATTEMPTS",
                    record_id=str(attempt_id),
                    timestamp=att.started_at,
                    fact=(
                        f"Candidate was active in attempt for {att.duration_seconds:.1f} "
                        f"seconds. Current state: {att.attempt_status}."
                    ),
                )
            ]
            s1 = SessionSummarySection(
                title="Exam Session Duration & State",
                content=(
                    f"Candidate {att.student_name} participated in examination "
                    f"{att.exam_id} for a total "
                    f"duration of {int(att.duration_seconds // 60)} minutes "
                    f"and {int(att.duration_seconds % 60)} seconds. "
                    f"The attempt began at {att.started_at or 'N/A'} "
                    f"and is currently in status '{att.attempt_status}'."
                ),
                citations=s1_citations,
            )

            # Section 2: Stream Continuity & Connectivity
            s2_citations = [
                EvidenceCitation(
                    source_domain="ATTEMPTS",
                    record_id=c.stream_id,
                    timestamp=c.timestamp,
                    fact=f"Stream continuity event: {c.event_type}",
                )
                for c in continuity
            ]
            s2 = SessionSummarySection(
                title="Stream Connectivity & Audio/Video Continuity",
                content=(
                    f"Network stream connection was evaluated as '{conn_status}'. "
                    f"A total of {gap_count} disconnection/reconnect event(s) were logged."
                ),
                citations=s2_citations,
            )

            # Section 3: AI-Observed Candidate Behavioral Flags
            s3_citations = [
                EvidenceCitation(
                    source_domain="INCIDENTS",
                    record_id=str(inc.incident_id),
                    timestamp=inc.timestamp,
                    fact=(
                        f"Observed {inc.category} (severity {inc.severity}, "
                        f"status {inc.status}, confidence {inc.confidence})"
                    ),
                )
                for inc in incidents
            ]
            s3_content = (
                f"{len(incidents)} candidate AI behavioral flag(s) were detected "
                "by automated proctoring models. "
                "NOTICE: Automated signals represent unconfirmed statistical observations "
                "and do not establish academic misconduct."
                if incidents
                else "Zero candidate behavioral flags were observed during this session."
            )
            s3 = SessionSummarySection(
                title="AI-Observed Candidate Behavioral Flags",
                content=s3_content,
                citations=s3_citations,
            )

            # Section 4: Human Review Decisions & Appeals
            s4_citations = [
                EvidenceCitation(
                    source_domain="APPEALS",
                    record_id=str(d.incident_id),
                    timestamp=d.decided_at,
                    fact=f"Human review decision: {d.decision}. Rationale: {d.rationale}",
                )
                for d in decisions
            ] + [
                EvidenceCitation(
                    source_domain="APPEALS",
                    record_id=str(a.appeal_id),
                    timestamp=a.decided_at,
                    fact=f"Supervisory appeal verdict: {a.status}. Grounds: {a.grounds}",
                )
                for a in appeals
            ]
            s4_content = (
                f"Authoritative human review completed for {len(decisions)} incident(s). "
                f"{confirmed_count} anomaly(ies) were confirmed, "
                f"and {overturned_count} appeal(s) were overturned."
            )
            s4 = SessionSummarySection(
                title="Human Review Decisions & Appeals",
                content=s4_content,
                citations=s4_citations,
            )

            # Executive Summary
            exec_summary = (
                f"Attempt {attempt_id} lasted {int(att.duration_seconds // 60)}m "
                f"{int(att.duration_seconds % 60)}s "
                f"with {conn_status} connectivity. Proctoring pipelines generated "
                f"{len(incidents)} candidate flag(s). "
                f"Human reviewers adjudicated {len(decisions)} flag(s), "
                f"confirming {confirmed_count} anomaly(ies). "
                f"Appeals overturned {overturned_count} finding(s)."
            )

            summary_view = SessionSummaryView(
                attempt_id=attempt_id,
                student_id=att.student_id,
                exam_id=att.exam_id,
                generated_at=now(),
                generation_mode=req.preferred_mode,
                cache_valid=True,
                cache_hash=cache_hash,
                time_in_exam_seconds=att.duration_seconds,
                connectivity_status=conn_status,
                continuity_gap_count=gap_count,
                verification_status="VERIFIED",
                observed_incident_count=len(incidents),
                human_reviewed_incident_count=len(decisions),
                confirmed_anomaly_count=confirmed_count,
                overturned_appeals_count=overturned_count,
                executive_summary=exec_summary,
                sections=[s1, s2, s3, s4],
                unsupported_claims_rejected=0,
            )

            # Persist in cache
            if cached is None:
                new_cache = SessionSummaryCacheRow(
                    id=uuid4(),
                    institution_id=tx.principal.institution_id,
                    attempt_id=attempt_id,
                    generation_mode=req.preferred_mode.value,
                    cache_hash=cache_hash,
                    summary_payload=summary_view.model_dump(mode="json"),
                    is_invalidated=False,
                    created_at=now(),
                    updated_at=now(),
                )
                tx.session.add(new_cache)
            else:
                cached.generation_mode = req.preferred_mode.value
                cached.cache_hash = cache_hash
                cached.summary_payload = summary_view.model_dump(mode="json")
                cached.is_invalidated = False
                cached.updated_at = now()

            await tx.session.flush()
            return summary_view

    async def answer_question(
        self, current: UserSession, attempt_id: UUID, req: QuestionAnsweringRequest
    ) -> QuestionAnsweringResponse:
        async with self.access.transaction(current) as tx:
            authorized, role_scope = await self._attempt_access.is_actor_authorized(
                tx, attempt_id, tx.principal.id
            )
            if not authorized:
                raise ApiError("FORBIDDEN", "Not authorized to query this attempt", 403)

            att = await self._attempt_access.get_attempt_context(tx, attempt_id)
            if att is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Attempt not found", 404)

            continuity = await self._attempt_access.get_continuity_facts(tx, attempt_id)
            incidents = await self._incident_access.get_incident_facts(tx, attempt_id)
            inc_ids = [inc.incident_id for inc in incidents]
            decisions = await self._appeals_access.get_decision_facts(tx, inc_ids)
            appeals = await self._appeals_access.get_appeal_facts(tx, inc_ids)

            q = req.question.lower().strip()
            citations: list[EvidenceCitation] = []
            answer: str
            is_supported: bool = True
            unsupported_reason: str | None = None
            confidence: float = 1.0

            # Grounded Facts Matching
            if any(
                term in q
                for term in {
                    "duration",
                    "how long",
                    "time spent",
                    "minutes",
                    "hours",
                    "start",
                    "ended",
                }
            ):
                mins = int(att.duration_seconds // 60)
                secs = int(att.duration_seconds % 60)
                answer = (
                    f"The candidate spent {mins} minutes and {secs} seconds in the examination "
                    f"(started at {att.started_at}, current state: {att.attempt_status})."
                )
                citations.append(
                    EvidenceCitation(
                        source_domain="ATTEMPTS",
                        record_id=str(attempt_id),
                        timestamp=att.started_at,
                        fact=f"Duration: {att.duration_seconds:.1f}s, state: {att.attempt_status}",
                    )
                )

            elif any(
                term in q
                for term in {
                    "disconnect",
                    "connection",
                    "connectivity",
                    "gap",
                    "interrupt",
                    "offline",
                }
            ):
                gaps = [c for c in continuity if c.event_type == "DISCONNECTED"]
                if gaps:
                    answer = (
                        f"The candidate experienced {len(gaps)} "
                        f"disconnection event(s) during the exam."
                    )
                    for g in gaps:
                        citations.append(
                            EvidenceCitation(
                                source_domain="ATTEMPTS",
                                record_id=g.stream_id,
                                timestamp=g.timestamp,
                                fact=f"Disconnection logged at {g.timestamp}",
                            )
                        )
                else:
                    answer = (
                        "No disconnection events were logged during the "
                        "candidate's exam attempt; connectivity was stable."
                    )
                    citations.append(
                        EvidenceCitation(
                            source_domain="ATTEMPTS",
                            record_id=str(attempt_id),
                            timestamp=att.started_at,
                            fact="Stream connectivity evaluated as continuous.",
                        )
                    )

            elif any(
                term in q
                for term in {
                    "incident",
                    "flag",
                    "suspicious",
                    "cheat",
                    "phone",
                    "person",
                    "multiple",
                    "gaze",
                    "anomaly",
                }
            ):
                if incidents:
                    answer = (
                        f"There were {len(incidents)} automated behavioral flag(s) observed: "
                        + ", ".join(
                            f"{inc.category} (severity {inc.severity}, status {inc.status})"
                            for inc in incidents
                        )
                        + (
                            ". NOTICE: AI flags are statistical "
                            "observations requiring human adjudication."
                        )
                    )
                    for inc in incidents:
                        citations.append(
                            EvidenceCitation(
                                source_domain="INCIDENTS",
                                record_id=str(inc.incident_id),
                                timestamp=inc.timestamp,
                                fact=(
                                    f"Incident {inc.category} "
                                    f"({inc.severity}) with status {inc.status}"
                                ),
                            )
                        )
                else:
                    answer = (
                        "No candidate behavioral incidents or "
                        "flags were observed during this attempt."
                    )
                    citations.append(
                        EvidenceCitation(
                            source_domain="INCIDENTS",
                            record_id=str(attempt_id),
                            timestamp=att.started_at,
                            fact="Zero automated proctoring flags logged.",
                        )
                    )

            elif any(
                term in q
                for term in {
                    "review",
                    "verdict",
                    "decision",
                    "adjudicat",
                    "appeal",
                    "overturn",
                    "dismiss",
                }
            ):
                if decisions or appeals:
                    dec_str = (
                        "; ".join(f"{d.decision} ('{d.rationale}')" for d in decisions)
                        if decisions
                        else "No review decisions"
                    )
                    app_str = (
                        "; ".join(f"{a.status} ('{a.grounds}')" for a in appeals)
                        if appeals
                        else "No appeals"
                    )
                    answer = f"Human adjudications: {dec_str}. Appeals: {app_str}."
                    for d in decisions:
                        citations.append(
                            EvidenceCitation(
                                source_domain="APPEALS",
                                record_id=str(d.incident_id),
                                timestamp=d.decided_at,
                                fact=f"Decision {d.decision}: {d.rationale}",
                            )
                        )
                    for a in appeals:
                        citations.append(
                            EvidenceCitation(
                                source_domain="APPEALS",
                                record_id=str(a.appeal_id),
                                timestamp=a.decided_at,
                                fact=f"Appeal {a.status}: {a.grounds}",
                            )
                        )
                else:
                    answer = (
                        "No human review decisions or student "
                        "appeals have been recorded for this attempt."
                    )
                    citations.append(
                        EvidenceCitation(
                            source_domain="APPEALS",
                            record_id=str(attempt_id),
                            timestamp=att.started_at,
                            fact="Zero adjudications or appeals logged.",
                        )
                    )

            else:
                # Reject unsupported/speculative questions to guarantee zero hallucinations
                is_supported = False
                unsupported_reason = (
                    "System records only track authenticated session telemetry, "
                    "AI signal candidate flags, "
                    "and human review verdicts. Speculation on candidate mental intent "
                    "or unrecorded external events is strictly rejected."
                )
                answer = (
                    "I cannot answer this question because no authoritative system "
                    "records exist for unverified external actions or candidate intent."
                )
                confidence = 0.0

            # Record immutable Q&A audit trail
            audit = QuestionAnsweringAuditRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                attempt_id=attempt_id,
                actor_id=tx.principal.id,
                question=req.question,
                answer=answer,
                is_supported=is_supported,
                citations=[c.model_dump(mode="json") for c in citations],
                confidence=confidence,
                created_at=now(),
            )
            tx.session.add(audit)
            await tx.session.flush()

            return QuestionAnsweringResponse(
                attempt_id=attempt_id,
                question=req.question,
                answer=answer,
                is_supported=is_supported,
                citations=citations,
                unsupported_reason=unsupported_reason,
                confidence=confidence,
                answered_at=now(),
            )
