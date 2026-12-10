"""Shared NLP Query Optimization, Keyword Extraction, Synonym Expansion, and Typo Tolerance.

Used identically by both the Overall System-Based RAG and the Session-Based RAG to guarantee
consistent normalization, lexical expansion, spelling correction, and metadata extraction
without duplicating retrieval preprocessing logic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

STOPWORDS: frozenset[str] = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "can",
    "could", "did", "do", "does", "doing", "done", "during", "for", "from",
    "get", "had", "has", "have", "having", "he", "her", "here", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "just", "me", "may", "might",
    "my", "of", "on", "or", "our", "out", "please", "should", "so", "some",
    "tell", "than", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "those", "to", "us", "was", "we", "were", "what", "when",
    "where", "which", "who", "whom", "why", "will", "with", "would", "you",
    "your", "about", "explain", "describe", "show", "give", "mean", "meaning",
    "define", "definition", "occur", "occurred", "happen", "happened", "there",
    "any", "all", "many", "much", "does", "used", "using", "work", "works",
})

# Domain phrase -> expanded related/synonym keywords (phrase matching adds focused domain terms).
PHRASE_EXPANSIONS: dict[str, list[tuple[str, float]]] = {
    "look away": [
        ("gaze", 0.85), ("gaze_deviation", 0.90), ("looking", 0.85), ("away", 0.80),
        ("head", 0.70), ("head_pose_deviation", 0.75), ("movement", 0.65),
        ("distraction", 0.70), ("diversion", 0.75), ("l2cs", 0.60), ("6drepnet", 0.55),
    ],
    "looking away": [
        ("gaze", 0.85), ("gaze_deviation", 0.90), ("look", 0.85), ("away", 0.80),
        ("head", 0.70), ("head_pose_deviation", 0.75), ("movement", 0.65),
        ("distraction", 0.70), ("diversion", 0.75), ("l2cs", 0.60),
    ],
    "head movement": [
        ("head_pose_deviation", 0.90), ("head", 0.85), ("pose", 0.80),
        ("yaw", 0.70), ("pitch", 0.70), ("roll", 0.65), ("6drepnet", 0.75),
        ("gaze", 0.55), ("distraction", 0.60),
    ],
    "head pose": [
        ("head_pose_deviation", 0.85), ("6drepnet", 0.80), ("euler", 0.70),
        ("yaw", 0.70), ("pitch", 0.70), ("roll", 0.65),
    ],
    "eye gaze": [
        ("gaze", 0.90), ("gaze_deviation", 0.85), ("l2cs", 0.80),
        ("l2cs-net", 0.80), ("diversion", 0.75), ("pitch", 0.65), ("yaw", 0.65),
    ],
    "cell phone": [
        ("phone", 0.90), ("mobile", 0.85), ("phone_detected", 0.90),
        ("yolo11n", 0.75), ("device", 0.75), ("unauthorized", 0.70),
    ],
    "mobile phone": [
        ("phone", 0.90), ("cell", 0.85), ("phone_detected", 0.90),
        ("yolo11n", 0.75), ("device", 0.75), ("unauthorized", 0.70),
    ],
    "face recognition": [
        ("face", 0.90), ("verification", 0.85), ("face_verification", 0.90),
        ("arcface", 0.85), ("resnet-50", 0.75), ("embedding", 0.80), ("embeddings", 0.75),
        ("identity", 0.80), ("biometric", 0.75), ("cosine", 0.65), ("scrfd", 0.65),
    ],
    "face detection": [
        ("face", 0.90), ("scrfd", 0.85), ("scrfd-10g", 0.85), ("detector", 0.75),
        ("face_presence", 0.75), ("landmarks", 0.65), ("2d-106", 0.60),
    ],
    "anti spoofing": [
        ("anti-spoofing", 0.90), ("spoofing", 0.85), ("liveness", 0.85),
        ("pad", 0.80), ("presentation_attack", 0.90), ("mobilenetv3", 0.75), ("acer", 0.65),
    ],
    "anti-spoofing": [
        ("spoofing", 0.85), ("liveness", 0.85), ("pad", 0.80),
        ("presentation_attack", 0.90), ("mobilenetv3", 0.75),
    ],
    "multiple people": [
        ("multiple_persons", 0.90), ("persons", 0.85), ("multiple", 0.85),
        ("person", 0.80), ("second", 0.65), ("bystander", 0.60), ("background", 0.60),
    ],
    "multiple faces": [
        ("multiple_persons", 0.85), ("multiple", 0.85), ("persons", 0.80),
        ("face", 0.75), ("second", 0.65),
    ],
    "suspicious events": [
        ("suspicious", 0.85), ("anomaly", 0.80), ("critical", 0.75), ("high", 0.70),
        ("severity", 0.75), ("alert", 0.80), ("violation", 0.70), ("flagged", 0.75),
        ("phone_detected", 0.65), ("multiple_persons", 0.65), ("gaze_deviation", 0.65),
        ("head_pose_deviation", 0.60), ("presentation_attack", 0.60),
    ],
    "academic integrity": [
        ("policy", 0.85), ("examination", 0.80), ("honesty", 0.75), ("misconduct", 0.75),
        ("cheating", 0.75), ("violation", 0.70), ("appeal", 0.65),
    ],
    "missed the examination": [
        ("absent", 0.90), ("attendance", 0.85), ("unjoined", 0.75), ("not_started", 0.70),
    ],
    "did not attend": [
        ("absent", 0.90), ("attendance", 0.85), ("missed", 0.80),
    ],
    "failed face verification": [
        ("identity_conflict", 0.90), ("mismatch", 0.85), ("review_required", 0.85),
        ("unverified", 0.80), ("attendance", 0.75), ("arcface", 0.70),
    ],
    "not verified": [
        ("unverified", 0.90), ("review_required", 0.85), ("pending_verification", 0.85),
        ("identity_conflict", 0.80), ("attendance", 0.75),
    ],
    "session history": [
        ("completed", 0.80), ("scheduled", 0.80), ("live", 0.75), ("canceled", 0.80),
        ("statistics", 0.85), ("sessions", 0.90),
    ],
    "session statistics": [
        ("completed", 0.85), ("scheduled", 0.85), ("live", 0.80), ("canceled", 0.85),
        ("total", 0.85), ("history", 0.80),
    ],
}

# Single-word synonym / related concept expansions.
SYNONYM_MAP: dict[str, list[tuple[str, float]]] = {
    "phone": [("cell", 0.80), ("mobile", 0.80), ("phone_detected", 0.85), ("smartphone", 0.75), ("device", 0.70), ("yolo11n", 0.60)],
    "cell": [("phone", 0.85), ("mobile", 0.80), ("phone_detected", 0.80)],
    "mobile": [("phone", 0.85), ("cell", 0.80), ("phone_detected", 0.80)],
    "smartphone": [("phone", 0.85), ("cell", 0.80), ("phone_detected", 0.80), ("mobile", 0.75)],
    "device": [("phone", 0.75), ("phone_detected", 0.70), ("unauthorized", 0.65), ("electronics", 0.60)],
    "gaze": [("gaze_deviation", 0.85), ("eye", 0.75), ("looking", 0.70), ("away", 0.70), ("diversion", 0.75), ("l2cs", 0.75), ("distraction", 0.65)],
    "distraction": [("gaze", 0.80), ("gaze_deviation", 0.80), ("head_pose_deviation", 0.75), ("away", 0.75), ("diversion", 0.70)],
    "distracted": [("gaze_deviation", 0.80), ("head_pose_deviation", 0.75), ("gaze", 0.75), ("away", 0.70)],
    "away": [("gaze_deviation", 0.80), ("gaze", 0.75), ("head_pose_deviation", 0.70), ("diversion", 0.70)],
    "glancing": [("gaze", 0.75), ("gaze_deviation", 0.80), ("looking", 0.70), ("away", 0.70)],
    "head": [("head_pose_deviation", 0.85), ("pose", 0.80), ("6drepnet", 0.75), ("movement", 0.65), ("euler", 0.60)],
    "pose": [("head", 0.80), ("head_pose_deviation", 0.85), ("6drepnet", 0.75), ("yaw", 0.65), ("pitch", 0.65)],
    "recognition": [("verification", 0.85), ("face_verification", 0.85), ("arcface", 0.85), ("identity", 0.80), ("embedding", 0.75), ("biometric", 0.75)],
    "verification": [("recognition", 0.80), ("face_verification", 0.85), ("arcface", 0.80), ("identity", 0.80), ("biometric", 0.75)],
    "biometric": [("arcface", 0.80), ("face_verification", 0.80), ("identity", 0.75), ("embedding", 0.75), ("embeddings", 0.70)],
    "identity": [("face_verification", 0.80), ("verification", 0.80), ("arcface", 0.75), ("biometric", 0.75), ("mismatch", 0.65)],
    "spoofing": [("anti-spoofing", 0.85), ("liveness", 0.85), ("presentation_attack", 0.90), ("pad", 0.80), ("mobilenetv3", 0.70)],
    "liveness": [("anti-spoofing", 0.85), ("spoofing", 0.85), ("presentation_attack", 0.85), ("pad", 0.80)],
    "deepfake": [("presentation_attack", 0.80), ("spoofing", 0.80), ("anti-spoofing", 0.75), ("liveness", 0.75)],
    "absent": [("absence", 0.85), ("missed", 0.80), ("attendance", 0.80), ("face_presence", 0.75), ("unjoined", 0.70)],
    "absence": [("absent", 0.85), ("missed", 0.80), ("attendance", 0.80), ("face_presence", 0.75)],
    "missed": [("absent", 0.85), ("attendance", 0.80), ("absence", 0.75)],
    "present": [("attended", 0.85), ("verified", 0.80), ("attendance", 0.80)],
    "attended": [("present", 0.85), ("attendance", 0.80), ("verified", 0.75)],
    "unverified": [("review_required", 0.85), ("pending_verification", 0.85), ("mismatch", 0.75), ("attendance", 0.75)],
    "conclude": [("completed", 0.85), ("finished", 0.80), ("ended", 0.75)],
    "concluded": [("completed", 0.85), ("finished", 0.80), ("ended", 0.75)],
    "upcoming": [("scheduled", 0.85), ("pending", 0.75), ("future", 0.70)],
    "cancelled": [("canceled", 0.90), ("revoked", 0.75)],
    "canceled": [("cancelled", 0.90), ("revoked", 0.75)],
    "missing": [("face_presence", 0.85), ("absent", 0.80), ("absence", 0.75)],
    "left": [("face_presence", 0.75), ("absent", 0.75), ("missing", 0.70)],
    "disconnect": [("camera_dropout", 0.85), ("dropout", 0.85), ("network", 0.75), ("webrtc", 0.70), ("reconnect", 0.70)],
    "dropout": [("camera_dropout", 0.85), ("disconnect", 0.80), ("network", 0.75), ("webrtc", 0.70)],
    "camera": [("webcam", 0.85), ("camera_dropout", 0.70), ("video", 0.65), ("webrtc", 0.60)],
    "webcam": [("camera", 0.85), ("video", 0.65), ("permissions", 0.65)],
    "suspicious": [("anomaly", 0.80), ("critical", 0.75), ("alert", 0.75), ("flagged", 0.75), ("severity", 0.70), ("high", 0.65), ("incident", 0.70)],
    "anomaly": [("suspicious", 0.80), ("critical", 0.75), ("alert", 0.75), ("flagged", 0.70), ("incident", 0.70)],
    "cheating": [("misconduct", 0.85), ("violation", 0.80), ("integrity", 0.75), ("suspicious", 0.70), ("policy", 0.70), ("prohibited", 0.65)],
    "misconduct": [("cheating", 0.85), ("violation", 0.80), ("integrity", 0.75), ("policy", 0.70)],
    "violation": [("misconduct", 0.80), ("cheating", 0.80), ("policy", 0.75), ("integrity", 0.70), ("alert", 0.65)],
    "alert": [("warning", 0.75), ("incident", 0.75), ("severity", 0.70), ("flagged", 0.70), ("suspicious", 0.65)],
    "warning": [("alert", 0.80), ("incident", 0.70), ("severity", 0.65)],
    "architecture": [("subsystems", 0.80), ("pipeline", 0.80), ("platform", 0.75), ("adapter", 0.70), ("multi-tenant", 0.65)],
    "model": [("models", 0.85), ("scrfd-10g", 0.70), ("arcface", 0.70), ("yolo11n", 0.70), ("6drepnet", 0.65), ("l2cs-net", 0.65), ("mobilenetv3", 0.65)],
    "models": [("model", 0.85), ("architecture", 0.70), ("scrfd-10g", 0.70), ("arcface", 0.70), ("yolo11n", 0.70), ("gemini", 0.65)],
    "gpu": [("cuda", 0.80), ("vram", 0.80), ("gtx", 0.75), ("1650", 0.70), ("hardware", 0.75), ("edge", 0.65)],
    "hardware": [("gpu", 0.80), ("gtx", 0.75), ("1650", 0.70), ("cpu", 0.70), ("vram", 0.70)],
    "privacy": [("governance", 0.80), ("isolation", 0.75), ("retention", 0.75), ("biometric", 0.70), ("rls", 0.65)],
    "lms": [("lti", 0.85), ("canvas", 0.80), ("moodle", 0.80), ("blackboard", 0.75), ("brightspace", 0.75), ("synchronization", 0.75)],
    "appeal": [("appeals", 0.85), ("forensic", 0.75), ("review", 0.75), ("committee", 0.75), ("14", 0.65)],
    "report": [("reports", 0.85), ("15-point", 0.80), ("summary", 0.75), ("pdf", 0.65), ("compliance", 0.70)],
    "attendance": [("present", 0.80), ("absent", 0.75), ("enrolled", 0.75), ("registered", 0.75), ("verified", 0.70), ("unverified", 0.65)],
    "rules": [("rule", 0.85), ("policy", 0.85), ("policies", 0.80), ("regulation", 0.80), ("protocol", 0.75), ("integrity", 0.70)],
    "policy": [("policies", 0.85), ("rule", 0.80), ("rules", 0.80), ("regulation", 0.75), ("protocol", 0.75), ("integrity", 0.70)],
    "accommodation": [("accommodations", 0.85), ("disability", 0.80), ("disabilities", 0.80), ("medical", 0.75), ("breaks", 0.70)],
    "latency": [("fps", 0.75), ("throttled", 0.70), ("sub-20ms", 0.65), ("hardware", 0.65), ("performance", 0.70)],
    "video": [("timecode", 0.80), ("timeline", 0.80), ("recording", 0.75), ("segment", 0.70), ("playback", 0.70)],
    "timestamp": [("timecode", 0.85), ("timeline", 0.75), ("time", 0.70)],
    "timestamps": [("timecode", 0.85), ("timeline", 0.75), ("time", 0.70)],
    "student": [("candidate", 0.85), ("students", 0.80)],
    "candidate": [("student", 0.85), ("candidates", 0.80)],
}

# Baseline curated vocabulary so typo correction works immediately even before extra chunks load.
BASE_DOMAIN_VOCAB: frozenset[str] = frozenset({
    "neuroproctor", "architecture", "system", "proctoring", "proctor", "invigilator",
    "student", "candidate", "examination", "exam", "session", "sessions", "telemetry",
    "face", "facial", "detection", "recognition", "verification", "identity",
    "biometric", "embeddings", "embedding", "arcface", "scrfd", "scrfd-10g",
    "landmarks", "2d-106", "6drepnet", "l2cs", "l2cs-net", "mobilenetv3", "yolo11n",
    "head", "pose", "movement", "movements", "gaze", "eye", "eyes", "looking", "away",
    "distraction", "diversion", "phone", "mobile", "cell", "device", "unauthorized",
    "multiple", "people", "person", "persons", "absent", "absence", "missing",
    "spoofing", "anti-spoofing", "liveness", "presentation", "attack", "pad",
    "suspicious", "anomaly", "anomalies", "alert", "alerts", "warning", "warnings",
    "critical", "severity", "incident", "incidents", "cheating", "misconduct",
    "violation", "violations", "academic", "integrity", "policy", "policies",
    "regulation", "regulations", "rules", "protocol", "protocols", "compliance",
    "attendance", "present", "registered", "enrolled", "report", "reports",
    "summary", "timeline", "timecode", "timecodes", "timestamp", "timestamps",
    "evidence", "video", "recording", "webcam", "camera", "dropout", "network",
    "webrtc", "troubleshoot", "troubleshooting", "hardware", "gpu", "cuda", "vram",
    "privacy", "governance", "retention", "multi-tenant", "segregation", "lti",
    "lms", "canvas", "moodle", "blackboard", "brightspace", "appeal", "appeals",
    "forensic", "accommodation", "accommodations", "disabilities", "gemini",
    "hybrid", "retrieval", "bm25", "semantic", "cosine", "threshold", "similarity",
    "bounding", "box", "false", "positive", "count", "confidence", "cancelled",
    "canceled", "cancellation", "scheduled", "completed", "declined", "reassigned",
})

# Tokens after the word "session" that are descriptive nouns/verbs rather than IDs.
_NON_ID_SESSION_FOLLOWERS: frozenset[str] = frozenset({
    "is", "was", "are", "were", "has", "had", "have", "will", "did", "does",
    "summary", "report", "details", "overview", "timeline", "data", "event",
    "events", "id", "code", "duration", "status", "info", "information", "log",
    "logs", "telemetry", "start", "started", "end", "ended", "completed",
    "scheduled", "canceled", "cancelled", "paused", "failed", "compliance",
    "attendance", "window", "record", "records", "statistics", "stats", "alert",
    "alerts", "intelligence", "rag", "based", "specific", "today", "tomorrow",
    "yesterday", "before", "after", "during", "within", "for", "of", "the", "a",
})

_CONVERSATION_FOLLOWUP_CUES: tuple[str, ...] = (
    " it ", " that ", " this ", " they ", " them ", " those ", " his ", " her ",
    " same ", " previous", " earlier", " more about", " elaborate", " tell me more",
    " what about", " how about", " why did that", " explain further",
)


def tokenize_text(text: str) -> list[str]:
    """Tokenize text into normalized alphanumeric/hyphen/underscore tokens of length >= 2."""
    return re.findall(r"\b[a-zA-Z0-9][a-zA-Z0-9_\-]{1,}\b", text.lower())


def stem_token(token: str) -> str:
    """Apply lightweight, predictable English/domain suffix normalization."""
    w = token.lower()
    if len(w) <= 3:
        return w
    # Protect model/identifier tokens containing digits
    if any(ch.isdigit() for ch in w):
        return w
    for suffix, repl in (
        ("ications", "ic"),
        ("ication", "ic"),
        ("izations", "iz"),
        ("ization", "iz"),
        ("ments", "ment"),
        ("ations", "at"),
        ("ation", "at"),
        ("ings", ""),
        ("ing", ""),
        ("ies", "y"),
        ("ied", "y"),
        ("ion", ""),
        ("ness", ""),
        ("ful", ""),
        ("ously", ""),
        ("ous", ""),
        ("ed", ""),
        ("es", ""),
        ("s", ""),
    ):
        if len(w) - len(suffix) >= 4 and w.endswith(suffix):
            return w[: -len(suffix)] + repl
    return w


def damerau_levenshtein(a: str, b: str) -> int:
    """Bounded Damerau-Levenshtein edit distance (supports adjacent transpositions)."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > 2:
        return 3
    dp = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        dp[i][0] = i
    for j in range(lb + 1):
        dp[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            val = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, dp[i - 2][j - 2] + cost)
            dp[i][j] = val
    return dp[la][lb]


@dataclass
class AnalyzedQuery:
    """Structured analysis of a user query for dual-RAG hybrid retrieval and reranking."""

    original_query: str
    normalized_query: str
    corrected_query: str
    core_keywords: list[str]
    stemmed_keywords: list[str]
    phrases: list[str]
    expanded_terms: dict[str, float]
    typo_corrections: dict[str, str] = field(default_factory=dict)
    session_reference: str | None = None
    in_text_session_reference: str | None = None
    explicit_session_requested: bool = False
    is_count_query: bool = False
    is_aggregate_query: bool = False
    retrieval_mode: str = "GENERAL_SYSTEM"
    context_terms: list[str] = field(default_factory=list)
    soft_system_affinity: float = 0.5
    soft_session_affinity: float = 0.5

    def build_weighted_terms(self) -> dict[str, float]:
        """Return merged term -> weight map combining exact, corrected, stemmed, and expanded terms."""
        weights: dict[str, float] = {}
        for kw in self.core_keywords:
            weights[kw] = max(weights.get(kw, 0.0), 1.0)
        for st in self.stemmed_keywords:
            weights[st] = max(weights.get(st, 0.0), 0.72)
        for term, w in self.expanded_terms.items():
            weights[term] = max(weights.get(term, 0.0), w)
        return weights


class QueryOptimizer:
    """Shared NLP query analyzer for keyword extraction, typo repair, and domain expansion."""

    def __init__(self, extra_vocab: Iterable[str] | None = None) -> None:
        self.vocab: set[str] = set(BASE_DOMAIN_VOCAB)
        if extra_vocab:
            self.register_vocabulary(extra_vocab)

    def register_vocabulary(self, terms: Iterable[str]) -> None:
        """Add domain/corpus tokens into the spelling-correction lexicon."""
        for t in terms:
            t_low = t.lower()
            if len(t_low) >= 3 and not any(ch.isdigit() for ch in t_low):
                self.vocab.add(t_low)

    def _correct_typo(self, token: str) -> str | None:
        """Return best spelling correction within bounded edit distance, or None."""
        if (
            len(token) < 4
            or token in self.vocab
            or token in STOPWORDS
            or any(ch.isdigit() for ch in token)
        ):
            return None

        max_dist = 1 if len(token) <= 5 else 2
        best_candidate: str | None = None
        best_dist = max_dist + 1

        for cand in self.vocab:
            if abs(len(cand) - len(token)) > max_dist:
                continue
            # Require shared initial or second character for long tokens to keep precision high
            if token[0] != cand[0] and (len(token) < 5 or token[1] != cand[0]):
                continue
            d = damerau_levenshtein(token, cand)
            if d <= max_dist and d < best_dist:
                best_dist = d
                best_candidate = cand
                if d == 1:
                    break

        return best_candidate

    @staticmethod
    def _extract_session_reference(
        query: str,
        explicit_session_code: str | None = None,
    ) -> tuple[str | None, bool]:
        """Extract explicit session ID/code without confusing normal prose with IDs."""
        if explicit_session_code:
            return explicit_session_code.strip().upper(), True

        m_gs = re.search(r"\b(GS-[A-Za-z0-9_-]+)\b", query, re.IGNORECASE)
        if m_gs:
            return m_gs.group(1).upper(), True

        m_sess = re.search(r"\b(SESS-[A-Za-z0-9_-]+)\b", query, re.IGNORECASE)
        if m_sess:
            return m_sess.group(1).upper(), True

        # Match "session 105", "session #105", "session A12"
        m_num = re.search(r"\bsession\s*#?:?\s*([A-Za-z0-9_-]{1,24})\b", query, re.IGNORECASE)
        if m_num:
            cand = m_num.group(1)
            if cand.lower() not in _NON_ID_SESSION_FOLLOWERS and any(ch.isdigit() for ch in cand):
                return cand.upper(), True

        m_uuid = re.search(
            r"\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b",
            query,
            re.IGNORECASE,
        )
        if m_uuid:
            return m_uuid.group(1), True

        return None, False

    @staticmethod
    def is_aggregate_session_query(query: str) -> bool:
        """Detect aggregate multi-session or history analytics questions without requiring a session ID."""
        q = re.sub(r"\s+", " ", (query or "").lower()).strip()
        in_text_ref, has_in_text = QueryOptimizer._extract_session_reference(query, explicit_session_code=None)
        if has_in_text and in_text_ref:
            return False
        aggregate_patterns = (
            r"\b(how many|total|count of|number of)\b.*\b(sessions|exams|examinations)\b",
            r"\b(sessions|exams|examinations)\b.*\b(completed|scheduled|canceled|cancelled|live|pending|upcoming|assigned|concluded|conducted|active|exist)\b",
            r"\b(my|all|list|show|compare)\b.*\b(sessions|examinations|session history|session statistics|exam statistics|upcoming exams)\b",
            r"\b(session history|session statistics|examination statistics|session stats|complete session statistics)\b",
            r"\bcompare\b.*\b(completed|canceled|cancelled|scheduled|live|month|semester|performance)\b",
            r"\b(this month|current month|this semester|current semester|upcoming)\b.*\b(session|sessions|exam|exams|examination|examinations|history|performance)\b",
        )
        return any(re.search(pat, q) for pat in aggregate_patterns)

    def analyze(
        self,
        query: str,
        conversation_history: list[dict[str, str]] | list[object] | None = None,
        explicit_session_code: str | None = None,
    ) -> AnalyzedQuery:
        """Normalize, correct spelling, extract keywords, expand synonyms, and compute affinities."""
        raw = (query or "").strip()
        normalized = re.sub(r"\s+", " ", raw.lower()).strip()
        raw_tokens = tokenize_text(normalized)

        typo_corrections: dict[str, str] = {}
        repaired_tokens: list[str] = []
        core_keywords: list[str] = []
        seen_kw: set[str] = set()

        for tok in raw_tokens:
            corr = self._correct_typo(tok)
            eff_tok = corr or tok
            if corr:
                typo_corrections[tok] = corr
            repaired_tokens.append(eff_tok)

            if eff_tok not in STOPWORDS and tok not in STOPWORDS:
                if eff_tok not in seen_kw:
                    core_keywords.append(eff_tok)
                    seen_kw.add(eff_tok)
                # Keep original non-stopword too if hyphenated or corrected
                if tok not in seen_kw and corr is None:
                    core_keywords.append(tok)
                    seen_kw.add(tok)

        # Normalize hyphenated compound forms (e.g. "anti-spoofing" -> "anti", "spoofing")
        for kw in list(core_keywords):
            if "-" in kw or "_" in kw:
                for sub in re.split(r"[-_]", kw):
                    if len(sub) >= 2 and sub not in STOPWORDS and sub not in seen_kw:
                        core_keywords.append(sub)
                        seen_kw.add(sub)

        corrected_query = normalized
        for bad, good in typo_corrections.items():
            corrected_query = re.sub(rf"\b{re.escape(bad)}\b", good, corrected_query)

        # Context-aware expansion from recent conversation turns if follow-up cues exist
        context_terms: list[str] = []
        history_session_ref: str | None = None
        if conversation_history:
            padded = f" {corrected_query} "
            is_followup = any(cue in padded for cue in _CONVERSATION_FOLLOWUP_CUES) or len(core_keywords) <= 2
            recent_items = conversation_history[-4:]
            for item in recent_items:
                content = item.get("content", "") if isinstance(item, dict) else getattr(item, "content", "")
                if not content:
                    continue
                if history_session_ref is None and is_followup:
                    ref, _ = self._extract_session_reference(content)
                    if ref:
                        history_session_ref = ref
                if is_followup:
                    for tok in tokenize_text(content):
                        if tok not in STOPWORDS and tok in self.vocab and tok not in seen_kw:
                            if tok not in context_terms:
                                context_terms.append(tok)

        in_text_ref, has_in_text_ref = self._extract_session_reference(raw, explicit_session_code=None)
        session_ref, explicit_session = self._extract_session_reference(raw, explicit_session_code)
        if not session_ref and history_session_ref:
            session_ref = history_session_ref
            explicit_session = True

        is_agg = self.is_aggregate_session_query(raw)
        if is_agg:
            # Aggregate queries inspect authorized user/institution history, not a passive UI dropdown code
            if not has_in_text_ref:
                session_ref = None
                explicit_session = False
            retrieval_mode = "AGGREGATE_SESSIONS"
        elif explicit_session or any(
            k in corrected_query
            for k in ("absent", "attendance", "present", "phone detected", "incidents", "look away", "this session", "failed face verification")
        ):
            retrieval_mode = "INDIVIDUAL_SESSION"
        else:
            retrieval_mode = "GENERAL_SYSTEM"

        # Detect multi-word domain phrases on corrected query
        matched_phrases: list[str] = []
        expanded_terms: dict[str, float] = {}

        for bad, good in typo_corrections.items():
            expanded_terms[good] = max(expanded_terms.get(good, 0.0), 0.90)

        for phrase, exp_list in PHRASE_EXPANSIONS.items():
            if phrase in corrected_query:
                matched_phrases.append(phrase)
                for term, weight in exp_list:
                    if term not in seen_kw:
                        expanded_terms[term] = max(expanded_terms.get(term, 0.0), weight)

        # Single-keyword synonym expansion
        stemmed_keywords: list[str] = []
        for kw in core_keywords:
            st = stem_token(kw)
            if st != kw and st not in stemmed_keywords:
                stemmed_keywords.append(st)
            for target in (kw, st):
                if target in SYNONYM_MAP:
                    for syn, weight in SYNONYM_MAP[target]:
                        if syn not in seen_kw:
                            expanded_terms[syn] = max(expanded_terms.get(syn, 0.0), weight)

        for ct in context_terms[:6]:
            expanded_terms[ct] = max(expanded_terms.get(ct, 0.0), 0.45)

        is_count_query = any(
            marker in corrected_query
            for marker in ("how many", "count", "number of", "times did", "how often", "total ")
        )

        # Soft continuous domain affinities (NEVER used to skip either RAG!)
        session_cues = {
            "session", "sessions", "student", "students", "candidate", "candidates",
            "occurred", "flagged", "alert", "alerts", "timecode", "timestamp",
            "timestamps", "attendance", "present", "absent", "invigilator", "canceled",
            "cancelled", "declined", "reassigned", "during", "started", "ended",
            "scheduled", "completed", "compliance",
        }
        system_cues = {
            "what", "architecture", "model", "models", "algorithm", "work", "policy",
            "policies", "rule", "rules", "regulation", "regulations", "system",
            "feature", "features", "documentation", "troubleshoot", "webcam",
            "webrtc", "lms", "lti", "privacy", "governance", "hardware", "gpu",
            "threshold", "arcface", "scrfd", "yolo11n", "6drepnet", "l2cs", "l2cs-net",
            "mobilenetv3", "gemini", "mean", "meaning", "definition", "explain",
        }

        all_kw_set = set(core_keywords) | set(expanded_terms.keys())
        sess_hits = len(all_kw_set & session_cues) + (2 if explicit_session else 0) + (1 if is_count_query else 0)
        sys_hits = len(all_kw_set & system_cues)
        if re.search(r"\b(what is|how does|explain|define|meaning of|difference between)\b", corrected_query):
            sys_hits += 2

        soft_session = min(1.0, 0.25 + 0.15 * sess_hits)
        soft_system = min(1.0, 0.25 + 0.15 * sys_hits)

        return AnalyzedQuery(
            original_query=raw,
            normalized_query=normalized,
            corrected_query=corrected_query,
            core_keywords=core_keywords,
            stemmed_keywords=stemmed_keywords,
            phrases=matched_phrases,
            expanded_terms=expanded_terms,
            typo_corrections=typo_corrections,
            session_reference=session_ref,
            in_text_session_reference=in_text_ref if has_in_text_ref else None,
            explicit_session_requested=explicit_session,
            is_count_query=is_count_query,
            is_aggregate_query=is_agg,
            retrieval_mode=retrieval_mode,
            context_terms=context_terms,
            soft_system_affinity=round(soft_system, 3),
            soft_session_affinity=round(soft_session, 3),
        )
