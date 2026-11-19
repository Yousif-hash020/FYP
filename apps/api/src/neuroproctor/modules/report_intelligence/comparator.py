"""Session Comparison Engine for cross-examination forensic intelligence."""

from __future__ import annotations

from uuid import UUID

from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.report_intelligence.contracts import SessionComparisonResult


class SessionComparator:
    """Compares multiple examination sessions to identify trends or cross-session anomalies."""

    def __init__(self, gemini_client: GeminiClient | None = None) -> None:
        self.client = gemini_client or GeminiClient()
        self.store = DemoUniversityStore.get_instance()

    async def compare_sessions(self, session_codes: list[str]) -> SessionComparisonResult:
        """Compares 2 or more sessions and outputs a comparative forensic summary."""
        sessions = [self.store.get_session_by_code(code) for code in session_codes]
        valid_sessions = [s for s in sessions if s is not None]

        if len(valid_sessions) < 2:
            # Fallback to comparing first 2 sessions
            valid_sessions = self.store.sessions[:2]

        codes = [s.session_code for s in valid_sessions]
        names = [s.student_name for s in valid_sessions]
        compliance_scores = [s.compliance_score for s in valid_sessions]
        critical_events = [s.critical_events for s in valid_sessions]

        phone_counts = []
        multi_counts = []

        for s in valid_sessions:
            evs = self.store.get_events_for_session(s.id)
            phone_counts.append(sum(1 for e in evs if e.category == "phone_detected"))
            multi_counts.append(sum(1 for e in evs if e.category == "multiple_persons"))

        # Calculate comparative similarity
        score_diff = abs(compliance_scores[0] - compliance_scores[1]) if len(compliance_scores) >= 2 else 0.0
        similarity = round(max(0.1, 1.0 - score_diff), 3)

        prompt = (
            f"Provide a concise comparative analysis between the following examination sessions:\n"
            f"Session 1: {codes[0]} ({names[0]}), Compliance: {compliance_scores[0]*100:.1f}%, Critical Events: {critical_events[0]}, Phones: {phone_counts[0]}\n"
            f"Session 2: {codes[1]} ({names[1]}), Compliance: {compliance_scores[1]*100:.1f}%, Critical Events: {critical_events[1]}, Phones: {phone_counts[1]}\n"
            f"Highlight key behavioral differences and invigilator review priorities."
        )

        system_inst = "You are NeuroProctor Forensic Comparison AI. Summarize differences objectively."
        res = await self.client.generate_content(prompt, system_instruction=system_inst, temperature=0.15)
        comp_summary = res.get("text", "").strip()

        if not comp_summary:
            comp_summary = (
                f"Comparative forensic evaluation across {codes[0]} and {codes[1]}: "
                f"Session {codes[0]} maintained a {compliance_scores[0]*100:.1f}% compliance rating with {critical_events[0]} critical alert(s). "
                f"Session {codes[1]} recorded {compliance_scores[1]*100:.1f}% compliance with {critical_events[1]} critical alert(s). "
                f"Relative behavioral consistency score is calculated at {similarity*100:.1f}%."
            )

        return SessionComparisonResult(
            session_codes=codes,
            student_names=names,
            compliance_scores=compliance_scores,
            critical_event_counts=critical_events,
            phone_incident_counts=phone_counts,
            multiple_person_counts=multi_counts,
            similarity_score=similarity,
            comparative_summary=comp_summary,
        )
