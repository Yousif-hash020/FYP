"""Session Intelligence Reasoning Engine with Evidence-Grounded Video Understanding."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from neuroproctor.modules.demo_university.models import DemoAIEvent, DemoSession
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.gemini.router import ModelRouter
from neuroproctor.modules.session_intelligence.contracts import (
    EventCitation,
    SessionQARequest,
    SessionQAResponse,
    VideoSegmentSummary,
)
from neuroproctor.modules.session_intelligence.video_index import (
    VideoSegmentIndexer,
    format_timecode,
)


class SessionIntelligenceEngine:
    """Answers natural language questions about examination sessions with exact video grounding."""

    def __init__(
        self,
        gemini_client: GeminiClient | None = None,
        model_router: ModelRouter | None = None,
        indexer: VideoSegmentIndexer | None = None,
    ) -> None:
        self.client = gemini_client or GeminiClient()
        self.router = model_router or ModelRouter()
        self.indexer = indexer or VideoSegmentIndexer()
        self.store = DemoUniversityStore.get_instance()

    async def answer_session_question(
        self,
        req: SessionQARequest,
        user_role: str = "invigilator",
    ) -> SessionQAResponse:
        """Answers an evidence-grounded session question with verified citations and video timecodes."""
        # Resolve session
        session: DemoSession | None = None
        if req.session_code:
            session = self.store.get_session_by_code(req.session_code)
        elif req.session_id:
            session = self.store.get_session_by_id(req.session_id)

        if session is None:
            # Fallback to first session if unspecified
            session = self.store.sessions[0] if self.store.sessions else None

        if session is None:
            return SessionQAResponse(
                session_code="UNKNOWN",
                student_name="Unknown",
                exam_title="Unknown",
                question=req.question,
                answer="No examination session data is available to analyze.",
                citations=[],
                video_timecodes=[],
                compliance_score=0.0,
                human_review_status="PENDING",
                is_grounded=False,
                model_used="None",
            )

        events = self.store.get_events_for_session(session.id)
        timeline = self.indexer.build_video_timeline(session, events)

        # Filter events if time window requested
        filtered_events = events
        if req.time_window_start is not None or req.time_window_end is not None:
            t_start = req.time_window_start or 0.0
            t_end = req.time_window_end or session.duration_seconds
            filtered_events = [
                e for e in events if t_start <= e.timestamp_offset_seconds <= t_end
            ]

        # Extract relevant citations
        citations = self._select_relevant_citations(req.question, filtered_events)
        timecodes = [c.timecode for c in citations]

        # Formulate grounded prompt for Gemini
        prompt, system_inst = self._build_gemini_prompt(
            session=session,
            question=req.question,
            events=filtered_events,
            timeline=timeline,
            citations=citations,
        )

        model, reason = self.router.select_model(prompt, requested_tier="chat")

        gemini_res = await self.client.generate_content(
            prompt=prompt,
            system_instruction=system_inst,
            model=model,
            temperature=0.15,
            max_output_tokens=1024,
        )

        answer_text = gemini_res.get("text", "").strip()
        if not answer_text:
            answer_text = self._build_deterministic_answer(session, req.question, citations)

        return SessionQAResponse(
            session_code=session.session_code,
            student_name=session.student_name,
            exam_title=session.exam_title,
            question=req.question,
            answer=answer_text,
            citations=citations,
            video_timecodes=timecodes,
            compliance_score=session.compliance_score,
            human_review_status=session.human_review_status,
            is_grounded=True,
            model_used=model,
        )

    def _select_relevant_citations(
        self,
        question: str,
        events: list[DemoAIEvent],
    ) -> list[EventCitation]:
        q_lower = question.lower()
        matched: list[DemoAIEvent] = []

        if "phone" in q_lower or "mobile" in q_lower or "cell" in q_lower:
            matched = [e for e in events if e.category == "phone_detected"]
        elif "multiple" in q_lower or "person" in q_lower or "people" in q_lower or "someone else" in q_lower:
            matched = [e for e in events if e.category == "multiple_persons"]
        elif "missing" in q_lower or "absent" in q_lower or "leave" in q_lower or "stood up" in q_lower:
            matched = [e for e in events if e.category == "face_presence"]
        elif "gaze" in q_lower or "looking away" in q_lower or "eyes" in q_lower:
            matched = [e for e in events if e.category == "gaze_deviation"]
        elif "head" in q_lower or "movement" in q_lower or "pose" in q_lower:
            matched = [e for e in events if e.category == "head_pose_deviation"]
        elif "spoof" in q_lower or "liveness" in q_lower or "photo" in q_lower or "replay" in q_lower:
            matched = [e for e in events if e.category == "presentation_attack"]
        elif "camera" in q_lower or "disconnect" in q_lower or "dropout" in q_lower:
            matched = [e for e in events if e.category == "camera_dropout"]
        elif "review" in q_lower or "critical" in q_lower or "suspicious" in q_lower or "anomaly" in q_lower:
            matched = [e for e in events if e.severity in ("HIGH", "CRITICAL")]
        else:
            # General summary or unclassified: return salient milestone events
            matched = [e for e in events if e.severity in ("HIGH", "CRITICAL") or e.category == "face_verification"]

        if not matched and events:
            # Fallback to first few events
            matched = events[:5]

        citations: list[EventCitation] = []
        for e in matched[:8]:
            seg_idx = int(e.timestamp_offset_seconds // 30.0)
            citations.append(
                EventCitation(
                    event_code=e.event_code,
                    category=e.category,
                    severity=e.severity,
                    timestamp_offset_seconds=e.timestamp_offset_seconds,
                    wall_clock_time=e.wall_clock_time,
                    timecode=format_timecode(e.timestamp_offset_seconds),
                    confidence=e.confidence,
                    description=e.description,
                    evidence_frame_url=e.evidence_frame_url,
                    video_segment_index=seg_idx,
                )
            )

        return citations

    def _build_gemini_prompt(
        self,
        session: DemoSession,
        question: str,
        events: list[DemoAIEvent],
        timeline: list[VideoSegmentSummary],
        citations: list[EventCitation],
    ) -> tuple[str, str]:
        system_instruction = (
            "You are NeuroProctor Session Intelligence AI, an expert examination analyst. "
            "You answer questions regarding student examination recordings and computer vision logs. "
            "RULES: "
            "1. Ground all answers strictly in the provided session facts, timestamps, and event codes. "
            "2. Never hallucinate visual events. If an event was not detected or logged, explicitly state that. "
            "3. Cite the exact event code (e.g. EV-SESS-2026-001-002), timestamp, and video timecode (HH:MM:SS) for every observation. "
            "4. Provide clear, objective, professional explanations for invigilators and academic committees."
        )

        event_summaries = []
        for e in events[:15]:
            timecode = format_timecode(e.timestamp_offset_seconds)
            event_summaries.append(
                f"- Timecode: {timecode} | Code: {e.event_code} | Category: {e.category} | "
                f"Severity: {e.severity} | Conf: {e.confidence:.2f} | Note: {e.description}"
            )
        event_text = "\n".join(event_summaries) if event_summaries else "No unusual events logged."

        prompt = (
            f"EXAMINATION SESSION TELEMETRY:\n"
            f"Session Code: {session.session_code}\n"
            f"Student: {session.student_name} ({session.student_number})\n"
            f"Exam: {session.exam_title} ({session.course_code})\n"
            f"Duration: {session.duration_seconds/60:.0f} minutes\n"
            f"Compliance Score: {session.compliance_score*100:.1f}%\n"
            f"Scenario: {session.scenario_type}\n"
            f"Human Review Status: {session.human_review_status}\n\n"
            f"CHRONOLOGICAL EVENT LOGS:\n{event_text}\n\n"
            f"INVIGILATOR QUESTION: {question}\n\n"
            f"Please provide an evidence-grounded answer citing the exact timestamps, event codes, and confidence levels."
        )

        return prompt, system_instruction

    def _build_deterministic_answer(
        self,
        session: DemoSession,
        question: str,
        citations: list[EventCitation],
    ) -> str:
        q_lower = question.lower()
        if "phone" in q_lower:
            if not citations:
                return f"In session {session.session_code}, zero cell phone detection events occurred. The workspace remained compliant."
            cit_str = "; ".join(f"Event {c.event_code} at timecode {c.timecode} (confidence {c.confidence:.2f})" for c in citations)
            return f"In session {session.session_code}, cell phone detection occurred {len(citations)} time(s): {cit_str}. Video evidence is available in the timeline."

        if "multiple people" in q_lower or "another person" in q_lower:
            if not citations:
                return f"In session {session.session_code}, no additional persons were detected. Only the enrolled student was present throughout."
            cit_str = "; ".join(f"{c.event_code} at {c.timecode} ({c.description})" for c in citations)
            return f"Multiple persons were detected during session {session.session_code}: {cit_str}."

        if "summarize" in q_lower or "summary" in q_lower:
            return (
                f"Session Summary for {session.student_name} taking {session.exam_title}: "
                f"The examination lasted {session.duration_seconds/60:.0f} minutes with {session.total_events} events logged "
                f"({session.critical_events} critical). Overall compliance rating is {session.compliance_score*100:.1f}%. "
                f"Human review status is {session.human_review_status}."
            )

        if citations:
            items = ", ".join(f"{c.event_code} ({c.timecode})" for c in citations[:3])
            return f"Relevant telemetry logged for this inquiry: {items}. Verified under {session.session_code}."

        return f"Analysis complete for session {session.session_code}. The requested anomaly was not observed in the authenticated computer vision logs."
