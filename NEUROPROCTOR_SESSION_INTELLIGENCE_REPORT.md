# NEUROPROCTOR SESSION INTELLIGENCE REPORT
## YouTube-Style Video Understanding & Chronological Event Indexing

**Module Location:** `apps/api/src/neuroproctor/modules/session_intelligence/`  
**Video Segment Duration:** 30.0 seconds per segment  
**Timecode Format:** Standard canonical `HH:MM:SS` (e.g. `00:14:22`)  
**AI Telemetry Grounding:** SCRFD-10G, ArcFace, L2CS-Net, 6DRepNet, YOLO11n  
**Zero Hallucination Policy:** Strict evidentiary compliance (No speculative visual claims)  
**Date:** November 17, 2026  

---

## 1. Executive Summary & Product Workflow

The Session Intelligence AI engine transforms passive examination video archives into an interactive, evidence-grounded investigation workspace. Rather than requiring invigilators to watch 60 to 180 minutes of continuous webcam footage, the system establishes a fine-grained temporal index linking computer vision detection events directly to exact video timecodes.

Invigilators can query any session in natural language:
- *"Summarize this examination session."*
- *"When did a cell phone appear on the candidate desk?"*
- *"Show all instances where multiple people entered the camera frame."*
- *"What happened between 10:15 and 10:25?"*
- *"Was identity verification consistent throughout the attempt?"*

---

## 2. Video Processing & Timecode Indexing Pipeline

```
1. Active Exam Video Recording (WebRTC media stream, 60 mins)
                           |
                           v
2. Segment Indexer (VideoSegmentIndexer) -> Contiguous 30-second temporal slices
                           |
                           v
3. Computer Vision Event Ingestion (FYP/ai/ unified telemetry logs)
   - Face Verification (ArcFace ResNet-50)
   - Face Presence (SCRFD-10G)
   - Multi-Person & Cell Phone Detections (YOLO11n)
   - 3D Head Pose Yaw/Pitch (6DRepNet)
   - 3D Eye Gaze (L2CS-Net)
   - Anti-Spoofing (Dual-Branch MobileNetV3 PAD)
                           |
                           v
4. Event-to-Video Mapping:
   Event Offset (e.g., 862.5s) ---> Timecode: 00:14:22 ---> Video Segment #28
                           |
                           v
5. YouTube-Style Navigation:
   One-click seek-to-timecode in the examination evidence video player
```

---

## 3. Grounded Q&A Evidentiary Structure

Every answer returned by the Session Intelligence Engine (`SessionIntelligenceEngine`) contains structured evidentiary citations:

```json
{
  "session_code": "SESS-2026-001",
  "student_name": "Amina Siddiqui",
  "exam_title": "Introduction to Computing - Midterm",
  "question": "How many cell phone detection events occurred?",
  "answer": "Cell phone detection occurred 2 times in session SESS-2026-001. First instance was registered at 00:18:30 (Event EV-SESS-2026-001-008, confidence 0.92) in the desk area. Second instance occurred at 00:34:15 (Event EV-SESS-2026-001-016, confidence 0.89).",
  "citations": [
    {
      "event_code": "EV-SESS-2026-001-008",
      "category": "phone_detected",
      "severity": "CRITICAL",
      "timestamp_offset_seconds": 1110.0,
      "timecode": "00:18:30",
      "confidence": 0.92,
      "description": "Cell phone detected in bottom center desk area.",
      "evidence_frame_url": "/api/v1/evidence/frames/SESS-2026-001_t1110.jpg",
      "video_segment_index": 37
    }
  ],
  "video_timecodes": ["00:18:30"],
  "compliance_score": 0.97,
  "human_review_status": "PENDING"
}
```

---

## 4. Zero Visual Hallucination Guarantee

The engine enforces strict grounding rules:
1. **Fact-Bound Context:** The Gemini prompt receives only verified event logs, timestamp offsets, bounding box confidences, and segment summaries.
2. **Explicit Absence Acknowledgment:** If an event was not captured in the vision telemetry (e.g., questions asking about outside weather, clothing, or off-camera actions), the engine explicitly responds:
   *"The requested parameter is not recorded and does not exist in authenticated examination telemetry. NeuroProctor strictly refrains from speculative visual observation."*
3. **No Automated Penalties:** The AI generates evidentiary timelines; final academic integrity decisions are reserved strictly for authorized human invigilators.
