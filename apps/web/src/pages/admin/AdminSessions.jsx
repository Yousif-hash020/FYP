import React, { useCallback, useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  CalendarClock,
  Check,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  GraduationCap,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
  UserCog,
  Users,
  UserX,
  X,
  XCircle,
} from "lucide-react";
import {
  cancelGroupSession,
  checkConflicts,
  createAndScheduleExam,
  createExam,
  createGroupSession,
  getGroupSession,
  listCourses,
  listExams,
  listGroupSessions,
  listInvigilators,
  listStudents,
  listUniversityBatches,
  listUniversityPrograms,
  listUniversitySections,
  getUniversityRoster,
  reassignGroupSession,
  updateGroupSession,
  updateGroupSessionSchedule,
  getSessionAttendance,
  manualReviewAttendance,
} from "../../services/groupSessionService";
import { apiErrorMessage } from "../../services/httpClient";

const inputStyle =
  "bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono w-full focus:outline-none focus:border-white/60";

const fmt = (d) =>
  d
    ? new Date(d).toLocaleString([], {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

const toInput = (d) => {
  if (!d) return "";
  const date = new Date(d);
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(
    date.getDate()
  )}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
};

export default function AdminSessions() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get("tab") || "ALL";
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filterTab, setFilterTab] = useState(initialTab);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Ancillary data for wizards
  const [exams, setExams] = useState([]);
  const [courses, setCourses] = useState([]);
  const [invigilators, setInvigilators] = useState([]);
  const [students, setStudents] = useState([]);

  // Modals
  const [showCreateModal, setShowCreateModal] = useState(() => searchParams.get("create") === "1");
  const [wizardStep, setWizardStep] = useState(1);
  const [creating, setCreating] = useState(false);

  // Create wizard state (Admin creates exam & schedules session in one unified workflow)
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [selectedExamId, setSelectedExamId] = useState("");
  const [sessionTitle, setSessionTitle] = useState("");
  const [selectedStudentIds, setSelectedStudentIds] = useState([]);
  const [studentSearch, setStudentSearch] = useState("");
  const [scheduledStart, setScheduledStart] = useState("");
  const [scheduledEnd, setScheduledEnd] = useState("");
  // No hidden defaults for date or time: Admin must explicitly choose scheduling window
  const [sessionDate, setSessionDate] = useState("");
  const [sessionStartTime, setSessionStartTime] = useState("");
  const [sessionEndTime, setSessionEndTime] = useState("");
  const [sessionEndDate, setSessionEndDate] = useState("");
  const [isOvernight, setIsOvernight] = useState(false);
  const [timeZone, setTimeZone] = useState("UTC");
  const [roomLocation, setRoomLocation] = useState("");
  const [selectedInvigilatorId, setSelectedInvigilatorId] = useState("");
  const [conflicts, setConflicts] = useState(null);
  const [checkingConflicts, setCheckingConflicts] = useState(false);
  const [highlightedSessionId, setHighlightedSessionId] = useState("");

  // University Batch Selection State
  const [selectionMode, setSelectionMode] = useState("BATCH"); // 'BATCH' | 'INDIVIDUAL'
  const [universityBatches, setUniversityBatches] = useState([]);
  const [universityPrograms, setUniversityPrograms] = useState([]);
  const [universitySections, setUniversitySections] = useState([]);
  const [selectedBatchCode, setSelectedBatchCode] = useState("SP23");
  const [selectedProgramCode, setSelectedProgramCode] = useState("BCS");
  const [selectedSectionCode, setSelectedSectionCode] = useState("C");
  const [universityRoster, setUniversityRoster] = useState(null);
  const [rosterLoading, setRosterLoading] = useState(false);

  // Reassignment Modal state
  const [reassignSession, setReassignSession] = useState(null);
  const [reassignInvigilatorId, setReassignInvigilatorId] = useState("");
  const [reassignReason, setReassignReason] = useState("");
  const [reassigning, setReassigning] = useState(false);

  // Cancel Modal state
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelling, setCancelling] = useState(false);

  // View Details Modal state
  const [viewSession, setViewSession] = useState(null);

  // Attendance Management Modal state (NP-FEATURE-21)
  const [attendanceSession, setAttendanceSession] = useState(null);
  const [attendanceSummary, setAttendanceSummary] = useState(null);
  const [attendanceLoading, setAttendanceLoading] = useState(false);
  const [attendanceFilter, setAttendanceFilter] = useState("ALL");
  const [manualReviewStudent, setManualReviewStudent] = useState(null);
  const [manualReviewStatus, setManualReviewStatus] = useState("PRESENT");
  const [manualReviewReason, setManualReviewReason] = useState("");
  const [manualReviewSubmitting, setManualReviewSubmitting] = useState(false);
  const [manualReviewError, setManualReviewError] = useState("");

  // Edit Session Modal state
  const [editScheduleSession, setEditScheduleSession] = useState(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDate, setEditDate] = useState("");
  const [editStartTime, setEditStartTime] = useState("");
  const [editEndTime, setEditEndTime] = useState("");
  const [editRoom, setEditRoom] = useState("");
  const [editTimezone, setEditTimezone] = useState("UTC");
  const [editInvigilatorId, setEditInvigilatorId] = useState("");
  const [editSelectedStudentIds, setEditSelectedStudentIds] = useState([]);
  const [editStudentSearch, setEditStudentSearch] = useState("");
  const [editOvernight, setEditOvernight] = useState(false);
  const [editEndDate, setEditEndDate] = useState("");
  const [savingSchedule, setSavingSchedule] = useState(false);
  const [loadingEditDetails, setLoadingEditDetails] = useState(false);

  // Create Exam Modal state (retained for backward compatibility, but unified workflow is primary)
  const [showExamModal, setShowExamModal] = useState(false);
  const [newExamCourseId, setNewExamCourseId] = useState("");
  const [newExamTitle, setNewExamTitle] = useState("");
  const [newExamDuration, setNewExamDuration] = useState(90);
  const [creatingExam, setCreatingExam] = useState(false);

  // Synchronize scheduled start & end ISO strings from date/time controls
  useEffect(() => {
    if (sessionDate && sessionStartTime && sessionEndTime) {
      const startIso = `${sessionDate}T${sessionStartTime}:00`;
      const endD = isOvernight && sessionEndDate ? sessionEndDate : sessionDate;
      const endIso = `${endD}T${sessionEndTime}:00`;
      setScheduledStart(startIso);
      setScheduledEnd(endIso);
    } else {
      setScheduledStart("");
      setScheduledEnd("");
    }
  }, [sessionDate, sessionStartTime, sessionEndTime, sessionEndDate, isOvernight]);

  // Lock background scroll and support Escape key when any modal is open
  const isAnyModalOpen = Boolean(
    showCreateModal || reassignSession || cancelTarget || viewSession || showExamModal || editScheduleSession || attendanceSession
  );

  useEffect(() => {
    if (!isAnyModalOpen) return;
    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setShowCreateModal(false);
        setReassignSession(null);
        setCancelTarget(null);
        setViewSession(null);
        setShowExamModal(false);
        setEditScheduleSession(null);
        setAttendanceSession(null);
      }
    };
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.body.style.overflow = originalOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [isAnyModalOpen]);

  const fetchAllData = useCallback(async () => {
    try {
      setLoading(true);
      setError("");
      const [sessData, examData, courseData, invigData, studentData, batchesData, progsData, sectsData, initialRoster] =
        await Promise.all([
          listGroupSessions({ limit: 200 }),
          listExams(),
          listCourses(),
          listInvigilators(true),
          listStudents("", 200, 0),
          listUniversityBatches().catch(() => []),
          listUniversityPrograms().catch(() => []),
          listUniversitySections().catch(() => []),
          getUniversityRoster("SP23", "BCS", "C").catch(() => null),
        ]);
      setSessions(sessData || []);
      setExams(examData || []);
      setCourses(courseData || []);
      setInvigilators(invigData || []);
      setStudents(studentData || []);
      setUniversityBatches(batchesData || []);
      setUniversityPrograms(progsData || []);
      setUniversitySections(sectsData || []);
      if (initialRoster) {
        setUniversityRoster(initialRoster);
        setSelectedStudentIds((prev) => (prev.length === 0 ? initialRoster.students.map((st) => st.id) : prev));
      }
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const handleOpenAttendance = useCallback(async (session) => {
    setAttendanceSession(session);
    setAttendanceLoading(true);
    setAttendanceFilter("ALL");
    setManualReviewStudent(null);
    setManualReviewError("");
    try {
      const data = await getSessionAttendance(session.id);
      setAttendanceSummary(data);
    } catch (err) {
      console.error("Failed to load attendance summary:", err);
      setError(apiErrorMessage(err, "Failed to load session attendance records."));
    } finally {
      setAttendanceLoading(false);
    }
  }, []);

  const handleManualReviewSubmit = useCallback(async (e) => {
    e?.preventDefault();
    if (!attendanceSession || !manualReviewStudent) return;
    if (!manualReviewReason || manualReviewReason.trim().length < 3) {
      setManualReviewError("A reason (minimum 3 characters) is required for manual override.");
      return;
    }
    setManualReviewSubmitting(true);
    setManualReviewError("");
    try {
      const updated = await manualReviewAttendance(attendanceSession.id, {
        student_id: manualReviewStudent.student_id,
        new_status: manualReviewStatus,
        reason: manualReviewReason.trim(),
      });
      setAttendanceSummary(updated);
      setManualReviewStudent(null);
      setManualReviewReason("");
      void fetchAllData();
    } catch (err) {
      setManualReviewError(apiErrorMessage(err, "Failed to save attendance override."));
    } finally {
      setManualReviewSubmitting(false);
    }
  }, [attendanceSession, manualReviewStudent, manualReviewStatus, manualReviewReason, fetchAllData]);

  const handleBatchChange = async (batch) => {
    setSelectedBatchCode(batch);
    setRosterLoading(true);
    try {
      const r = await getUniversityRoster(batch, selectedProgramCode, selectedSectionCode);
      setUniversityRoster(r);
      if (r?.students) {
        setSelectedStudentIds(r.students.map((st) => st.id));
      }
    } catch (e) {
      console.warn("Roster fetch error:", e);
    } finally {
      setRosterLoading(false);
    }
  };

  const handleProgramChange = async (prog) => {
    setSelectedProgramCode(prog);
    setRosterLoading(true);
    try {
      const r = await getUniversityRoster(selectedBatchCode, prog, selectedSectionCode);
      setUniversityRoster(r);
      if (r?.students) {
        setSelectedStudentIds(r.students.map((st) => st.id));
      }
    } catch (e) {
      console.warn("Roster fetch error:", e);
    } finally {
      setRosterLoading(false);
    }
  };

  const handleSectionChange = async (sect) => {
    setSelectedSectionCode(sect);
    setRosterLoading(true);
    try {
      const r = await getUniversityRoster(selectedBatchCode, selectedProgramCode, sect);
      setUniversityRoster(r);
      if (r?.students) {
        setSelectedStudentIds(r.students.map((st) => st.id));
      }
    } catch (e) {
      console.warn("Roster fetch error:", e);
    } finally {
      setRosterLoading(false);
    }
  };

  useEffect(() => {
    fetchAllData();
  }, [fetchAllData]);

  // Filtered sessions
  const filteredSessions = useMemo(() => {
    if (filterTab === "PENDING") {
      return sessions.filter((s) => s.assignment_status === "PENDING");
    }
    if (filterTab === "ACCEPTED") {
      return sessions.filter((s) => s.assignment_status === "ACCEPTED");
    }
    if (filterTab === "DECLINED") {
      return sessions.filter((s) => s.assignment_status === "DECLINED");
    }
    if (filterTab === "IN_PROGRESS" || filterTab === "ACTIVE") {
      return sessions.filter((s) => s.status === "IN_PROGRESS");
    }
    if (filterTab === "COMPLETED") {
      return sessions.filter((s) => s.status === "COMPLETED");
    }
    if (filterTab === "CANCELLED") {
      return sessions.filter((s) => s.status === "CANCELLED");
    }
    return sessions;
  }, [sessions, filterTab]);

  // Conflict checking in create wizard
  const runConflictCheck = useCallback(async () => {
    if (!scheduledStart || !scheduledEnd) return;
    try {
      setCheckingConflicts(true);
      const res = await checkConflicts({
        scheduled_start: new Date(scheduledStart).toISOString(),
        scheduled_end: new Date(scheduledEnd).toISOString(),
        student_ids: selectedStudentIds,
        invigilator_id: selectedInvigilatorId || undefined,
      });
      setConflicts(res);
    } catch (err) {
      console.warn("Conflict check error:", err);
    } finally {
      setCheckingConflicts(false);
    }
  }, [scheduledStart, scheduledEnd, selectedStudentIds, selectedInvigilatorId]);

  useEffect(() => {
    if (scheduledStart && scheduledEnd) {
      runConflictCheck();
    }
  }, [scheduledStart, scheduledEnd, selectedStudentIds, selectedInvigilatorId, runConflictCheck]);

  // Handle Create Examination and Group Session (Unified Workflow)
  const handleCreateGroupSession = async () => {
    try {
      setCreating(true);
      setError("");

      if (!selectedCourseId && !selectedExamId) {
        setError("Please select a subject / course for the examination.");
        setCreating(false);
        return;
      }
      if (!sessionTitle.trim()) {
        setError("Examination title is mandatory.");
        setCreating(false);
        return;
      }
      if (selectedStudentIds.length === 0) {
        setError("At least one registered student participant must be selected.");
        setCreating(false);
        return;
      }
      if (!sessionDate) {
        setError("Examination date is mandatory.");
        setCreating(false);
        return;
      }
      if (!sessionStartTime || !sessionEndTime) {
        setError("Examination start time and end time are mandatory.");
        setCreating(false);
        return;
      }
      if (!selectedInvigilatorId) {
        setError("Primary invigilator selection is mandatory. No automatic assignment is permitted.");
        setCreating(false);
        return;
      }

      const startDt = new Date(scheduledStart);
      const endDt = new Date(scheduledEnd);
      if (isNaN(startDt.getTime()) || isNaN(endDt.getTime())) {
        setError("Please specify a valid session date, start time, and end time.");
        setCreating(false);
        return;
      }
      if (endDt <= startDt) {
        setError("Scheduled end time must be later than scheduled start time.");
        setCreating(false);
        return;
      }
      const durMins = (endDt.getTime() - startDt.getTime()) / 60000;
      if (durMins < 5) {
        setError("Session duration must be at least 5 minutes.");
        setCreating(false);
        return;
      }

      let created;
      if (selectedCourseId) {
        // Unified flow: creates both DemoExamRow and DemoGroupSessionRow atomically
        created = await createAndScheduleExam({
          course_id: selectedCourseId,
          title: sessionTitle.trim(),
          primary_invigilator_id: selectedInvigilatorId,
          scheduled_start: startDt.toISOString(),
          scheduled_end: endDt.toISOString(),
          student_ids: selectedStudentIds,
          timezone: timeZone,
          room_location: roomLocation || undefined,
        });
      } else {
        // Fallback for existing exam linkage
        created = await createGroupSession({
          exam_id: selectedExamId,
          title: sessionTitle.trim(),
          primary_invigilator_id: selectedInvigilatorId,
          scheduled_start: startDt.toISOString(),
          scheduled_end: endDt.toISOString(),
          student_ids: selectedStudentIds,
          room_location: roomLocation || undefined,
        });
      }

      setSuccessMsg(
        `Examination session "${created.title}" [${created.session_code}] scheduled successfully! Assigned to ${created.primary_invigilator_name || "selected invigilator"} (${timeZone}).`
      );
      setShowCreateModal(false);
      resetWizard();
      setFilterTab("ALL");
      setHighlightedSessionId(created.id);
      await fetchAllData();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCreating(false);
    }
  };

  const resetWizard = () => {
    setWizardStep(1);
    setSelectedCourseId("");
    setSelectedExamId("");
    setSessionTitle("");
    setSelectedStudentIds([]);
    setStudentSearch("");
    setSessionDate("");
    setSessionStartTime("");
    setSessionEndTime("");
    setSessionEndDate("");
    setIsOvernight(false);
    setTimeZone("UTC");
    setScheduledStart("");
    setScheduledEnd("");
    setRoomLocation("");
    setSelectedInvigilatorId("");
    setConflicts(null);
  };

  // Open Edit Session Modal
  const openEditScheduleModal = async (s) => {
    setEditScheduleSession(s);
    setEditTitle(s.title || "");
    setEditRoom(s.room_location || "");
    setEditTimezone(s.timezone || "UTC");
    setEditInvigilatorId(s.primary_invigilator_id || "");
    setEditSelectedStudentIds([]);
    setEditStudentSearch("");

    if (s.scheduled_start && s.scheduled_end) {
      const startD = new Date(s.scheduled_start);
      const endD = new Date(s.scheduled_end);
      const pad = (n) => String(n).padStart(2, "0");
      const sDateStr = `${startD.getFullYear()}-${pad(startD.getMonth() + 1)}-${pad(startD.getDate())}`;
      const eDateStr = `${endD.getFullYear()}-${pad(endD.getMonth() + 1)}-${pad(endD.getDate())}`;
      setEditDate(sDateStr);
      setEditStartTime(`${pad(startD.getHours())}:${pad(startD.getMinutes())}`);
      setEditEndTime(`${pad(endD.getHours())}:${pad(endD.getMinutes())}`);
      if (sDateStr !== eDateStr) {
        setEditOvernight(true);
        setEditEndDate(eDateStr);
      } else {
        setEditOvernight(false);
        setEditEndDate("");
      }
    } else {
      setEditDate("");
      setEditStartTime("");
      setEditEndTime("");
      setEditOvernight(false);
      setEditEndDate("");
    }

    try {
      setLoadingEditDetails(true);
      const full = await getGroupSession(s.id);
      if (full && full.participants) {
        setEditSelectedStudentIds(full.participants.map((p) => p.student_id));
      }
    } catch (err) {
      console.warn("Could not fetch detailed participants for session edit:", err);
    } finally {
      setLoadingEditDetails(false);
    }
  };

  const editFilteredStudents = useMemo(() => {
    if (!editStudentSearch.trim()) return students;
    const q = editStudentSearch.toLowerCase().trim();
    return students.filter(
      (st) =>
        st.full_name.toLowerCase().includes(q) ||
        st.student_number.toLowerCase().includes(q) ||
        (st.department && st.department.toLowerCase().includes(q))
    );
  }, [students, editStudentSearch]);

  const toggleEditStudent = (id) => {
    setEditSelectedStudentIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  // Handle Save Session Updates
  const handleSaveSchedule = async (e) => {
    e.preventDefault();
    if (!editScheduleSession || !editTitle.trim() || !editDate || !editStartTime || !editEndTime) {
      setError("Please specify title, date, start time, and end time to update session.");
      return;
    }
    if (!editInvigilatorId) {
      setError("An active invigilator must be assigned.");
      return;
    }
    if (editSelectedStudentIds.length === 0) {
      setError("At least one student participant must be selected.");
      return;
    }
    try {
      setSavingSchedule(true);
      setError("");
      const startIso = `${editDate}T${editStartTime}:00`;
      const endD = editOvernight && editEndDate ? editEndDate : editDate;
      const endIso = `${endD}T${editEndTime}:00`;
      const sDt = new Date(startIso);
      const eDt = new Date(endIso);
      if (isNaN(sDt.getTime()) || isNaN(eDt.getTime())) {
        setError("Invalid date or time values provided.");
        setSavingSchedule(false);
        return;
      }
      if (eDt <= sDt) {
        setError("Scheduled end time must be later than scheduled start time.");
        setSavingSchedule(false);
        return;
      }
      await updateGroupSession(editScheduleSession.id, {
        title: editTitle.trim(),
        scheduled_start: sDt.toISOString(),
        scheduled_end: eDt.toISOString(),
        timezone: editTimezone || "UTC",
        room_location: editRoom.trim() || undefined,
        primary_invigilator_id: editInvigilatorId,
        student_ids: editSelectedStudentIds,
      });
      setSuccessMsg(`Examination session ${editScheduleSession.session_code} updated successfully.`);
      setEditScheduleSession(null);
      await fetchAllData();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setSavingSchedule(false);
    }
  };

  // Handle Reassignment
  const handleReassign = async () => {
    if (!reassignSession || !reassignInvigilatorId) return;
    try {
      setReassigning(true);
      setError("");
      await reassignGroupSession(
        reassignSession.id,
        reassignInvigilatorId,
        reassignReason || undefined
      );
      setSuccessMsg("Session reassigned successfully! New invigilator notified.");
      setReassignSession(null);
      setReassignInvigilatorId("");
      setReassignReason("");
      fetchAllData();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setReassigning(false);
    }
  };

  // Handle Cancel
  const handleCancelSession = async () => {
    if (!cancelTarget) return;
    try {
      setCancelling(true);
      setError("");
      await cancelGroupSession(cancelTarget.id, cancelReason || undefined);
      setSuccessMsg("Session cancelled successfully.");
      setCancelTarget(null);
      setCancelReason("");
      fetchAllData();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCancelling(false);
    }
  };

  // Handle Create Exam
  const handleCreateExam = async (e) => {
    e.preventDefault();
    try {
      setCreatingExam(true);
      setError("");
      await createExam({
        course_id: newExamCourseId,
        title: newExamTitle,
        duration_minutes: Number(newExamDuration),
      });
      setSuccessMsg("Examination created successfully.");
      setShowExamModal(false);
      setNewExamTitle("");
      fetchAllData();
    } catch (err) {
      setError(apiErrorMessage(err));
    } finally {
      setCreatingExam(false);
    }
  };

  const filteredStudents = useMemo(() => {
    if (!studentSearch.trim()) return students;
    const q = studentSearch.toLowerCase();
    return students.filter(
      (s) =>
        s.full_name.toLowerCase().includes(q) ||
        s.student_number.toLowerCase().includes(q) ||
        s.department.toLowerCase().includes(q)
    );
  }, [students, studentSearch]);

  const toggleStudent = (id) => {
    setSelectedStudentIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const selectAllFiltered = () => {
    const ids = filteredStudents.map((s) => s.id);
    setSelectedStudentIds((prev) => Array.from(new Set([...prev, ...ids])));
  };

  const clearSelection = () => {
    setSelectedStudentIds([]);
  };

  return (
    <div className="space-y-6 flex flex-col min-h-[calc(100vh-120px)]">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 shrink-0">
        <div>
          <h1
            className="text-2xl font-bold text-white tracking-widest uppercase flex items-center gap-3"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            <CalendarClock className="w-6 h-6 text-blue-400" /> Group Examination & Session Control
          </h1>
          <p className="text-xs text-gray-400 tracking-[0.2em] uppercase mt-1">
            Schedule group sessions, assign invigilators, manage acceptance & reassignments
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              resetWizard();
              setShowCreateModal(true);
            }}
            className="px-4 py-2 bg-blue-600/30 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold flex items-center gap-2 hover:bg-blue-600/50"
          >
            <Plus className="w-4 h-4 text-blue-400" /> Create &amp; Schedule Examination
          </button>
          <button
            onClick={fetchAllData}
            disabled={loading}
            className="p-2 border border-white/10 text-white/50 hover:text-white hover:bg-white/5"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-300 text-xs flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError("")}><X className="w-4 h-4" /></button>
        </div>
      )}
      {successMsg && (
        <div data-testid="success-banner" className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center justify-between">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")}><X className="w-4 h-4" /></button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex border-b border-white/10 text-xs font-mono uppercase tracking-widest">
        {[
          { key: "ALL", label: `All Sessions (${sessions.length})` },
          {
            key: "IN_PROGRESS",
            label: `Active / Live (${sessions.filter((s) => s.status === "IN_PROGRESS").length})`,
          },
          {
            key: "PENDING",
            label: `Pending Assignment (${sessions.filter((s) => s.assignment_status === "PENDING").length})`,
          },
          {
            key: "ACCEPTED",
            label: `Accepted (${sessions.filter((s) => s.assignment_status === "ACCEPTED").length})`,
          },
          {
            key: "COMPLETED",
            label: `Completed (${sessions.filter((s) => s.status === "COMPLETED").length})`,
          },
          {
            key: "DECLINED",
            label: `Declined (${sessions.filter((s) => s.assignment_status === "DECLINED").length})`,
          },
          {
            key: "CANCELLED",
            label: `Cancelled (${sessions.filter((s) => s.status === "CANCELLED").length})`,
          },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setFilterTab(tab.key)}
            className={`px-4 py-3 border-b-2 font-bold transition-colors ${
              filterTab === tab.key
                ? "border-blue-500 text-blue-400 bg-white/5"
                : "border-transparent text-white/40 hover:text-white/80"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Session Cards List */}
      <div className="flex-1 overflow-y-auto">
        {loading && (
          <div className="p-12 text-center text-white/40 font-mono text-xs uppercase tracking-widest animate-pulse">
            Loading group sessions...
          </div>
        )}

        {!loading && filteredSessions.length === 0 && (
          <div className="p-12 text-center border border-white/10 border-dashed text-white/30 font-mono text-xs uppercase tracking-widest">
            No group examination sessions match the selected filter.
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6 pb-6">
          {filteredSessions.map((s) => {
            const isDeclined = s.assignment_status === "DECLINED";
            const isPending = s.assignment_status === "PENDING";
            const isAccepted = s.assignment_status === "ACCEPTED";
            const isExpired = s.assignment_status === "EXPIRED";
            const isRevoked = s.assignment_status === "REVOKED";
            const isCancelled = s.status === "CANCELLED" || s.status === "CANCELED";
            const isCompleted = s.status === "COMPLETED";
            const isLive = s.status === "IN_PROGRESS" || s.status === "LIVE";
            const isScheduled = s.status === "SCHEDULED";
            const canReassign = isScheduled && (isPending || isDeclined || isExpired || isRevoked);

            return (
              <div
                key={s.id}
                className={`glass-panel p-5 border relative overflow-hidden flex flex-col justify-between ${
                  s.id === highlightedSessionId
                    ? "border-emerald-500 ring-2 ring-emerald-500/50 bg-emerald-950/20"
                    : isDeclined
                    ? "border-red-500/40 bg-red-950/10"
                    : isExpired
                    ? "border-amber-500/40 bg-amber-950/10"
                    : isPending
                    ? "border-yellow-500/30"
                    : "border-white/10"
                }`}
              >
                <div>
                  {/* Card Header */}
                  <div className="flex items-start justify-between mb-3">
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="text-[10px] font-mono font-bold px-2 py-0.5 bg-white/10 border border-white/20 text-white/80 uppercase">
                          {s.session_code}
                        </span>
                        {s.id === highlightedSessionId && (
                          <span className="text-[9px] font-mono font-bold px-1.5 py-0.5 bg-emerald-500/30 border border-emerald-400 text-emerald-300 uppercase animate-pulse">
                            Newly Scheduled
                          </span>
                        )}
                      </div>
                      <h3
                        className="text-sm font-bold tracking-wider uppercase text-white mt-2"
                        style={{ fontFamily: "'Space Grotesk', sans-serif" }}
                      >
                        {s.title}
                      </h3>
                      <div className="text-[10px] text-blue-400 font-mono mt-0.5">
                        {s.course_code} · {s.exam_title}
                      </div>
                    </div>
                    {/* Status Badges */}
                    <div className="flex flex-col items-end gap-1">
                      <span
                        className={`px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border ${
                          isCancelled
                            ? "border-gray-500 text-gray-400 bg-gray-500/10"
                            : isCompleted
                            ? "border-emerald-500/60 text-emerald-300 bg-emerald-950/40"
                            : isLive
                            ? "border-emerald-500 text-emerald-400 bg-emerald-500/10 animate-pulse"
                            : "border-blue-500/50 text-blue-400 bg-blue-500/10"
                        }`}
                      >
                        {isCompleted && s.actual_end
                          ? `COMPLETED (${new Date(s.actual_end).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})`
                          : s.status}
                      </span>

                      <span
                        className={`px-2 py-0.5 text-[9px] uppercase tracking-widest font-bold border flex items-center gap-1 ${
                          isAccepted
                            ? "border-emerald-500/50 text-emerald-400 bg-emerald-500/10"
                            : isDeclined
                            ? "border-red-500 text-red-300 bg-red-500/20"
                            : isExpired
                            ? "border-amber-500 text-amber-300 bg-amber-500/20"
                            : isPending
                            ? "border-yellow-500/50 text-yellow-300 bg-yellow-500/10"
                            : "border-white/10 text-white/40"
                        }`}
                      >
                        {isAccepted && <Check className="w-3 h-3" />}
                        {isDeclined && <XCircle className="w-3 h-3" />}
                        {isExpired && <Clock className="w-3 h-3 text-amber-400" />}
                        {isPending && <Clock className="w-3 h-3" />}
                        DUTY: {s.assignment_status}
                      </span>
                    </div>
                  </div>

                  {/* Declined Notice Alert */}
                  {isDeclined && (
                    <div className="my-3 p-2.5 bg-red-500/20 border border-red-500/50 text-red-200 text-xs font-mono">
                      <div className="font-bold flex items-center gap-1 text-red-300">
                        <ShieldAlert className="w-3.5 h-3.5 text-red-400" /> Invigilator Declined Assignment
                      </div>
                      <div className="mt-1 text-[11px] text-white/80">
                        Reason: {s.decline_reason || "No decline reason specified."}
                      </div>
                      <div className="mt-1 text-[9px] text-red-300">
                        Action required: Reassign to an active invigilator below.
                      </div>
                    </div>
                  )}

                  {/* Expired Duty Alert */}
                  {isExpired && (
                    <div className="my-3 p-2.5 bg-amber-500/20 border border-amber-500/50 text-amber-200 text-xs font-mono">
                      <div className="font-bold flex items-center gap-1 text-amber-300">
                        <Clock className="w-3.5 h-3.5 text-amber-400" /> Acceptance Deadline Expired
                      </div>
                      <div className="mt-1 text-[11px] text-white/80">
                        Invigilator did not accept duty within the 24-hour window.
                      </div>
                      <div className="mt-1 text-[9px] text-amber-300">
                        Action required: Reassign duty to an available invigilator.
                      </div>
                    </div>
                  )}

                  {/* Session Details with Explicit Date & Times (NP-BUG-11) */}
                  <div className="space-y-1.5 my-3 text-[11px] text-white/60 font-mono border-t border-b border-white/5 py-2.5">
                    <div className="flex justify-between">
                      <span className="text-white/40">Date:</span>
                      <span className="text-white font-bold">{s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "TBD"}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-white/40">Start - End Time:</span>
                      <span className="text-emerald-400 font-bold">
                        {s.scheduled_start ? new Date(s.scheduled_start).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "TBD"} — {s.scheduled_end ? new Date(s.scheduled_end).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "TBD"}
                      </span>
                    </div>
                    {isPending && s.acceptance_deadline && (
                      <div className="flex justify-between text-amber-300">
                        <span className="text-amber-400/80">Accept Before:</span>
                        <span className="font-bold">
                          {new Date(s.acceptance_deadline).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
                        </span>
                      </div>
                    )}
                    <div className="flex justify-between">
                      <span className="text-white/40">Duration:</span>
                      <span className="text-white/80">{s.duration_minutes} mins</span>
                    </div>
                    {s.room_location && (
                      <div className="flex justify-between">
                        <span className="text-white/40">Location:</span>
                        <span className="text-white/80">{s.room_location}</span>
                      </div>
                    )}
                    <div className="flex justify-between">
                      <span className="text-white/40">Primary Invigilator:</span>
                      <span className="text-blue-300 font-bold">{s.primary_invigilator_name}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-white/40">Enrolled Students:</span>
                      <span className="text-white/90 font-bold flex items-center gap-1">
                        <Users className="w-3 h-3 text-white/50" /> {s.participant_count}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Card Actions */}
                <div className="pt-2 flex items-center gap-2 border-t border-white/10">
                  <button
                    onClick={() => setViewSession(s)}
                    className="flex-1 py-1.5 bg-white/5 hover:bg-white/10 text-white/80 text-[10px] uppercase tracking-widest font-bold border border-white/10 flex items-center justify-center gap-1"
                  >
                    <Eye className="w-3 h-3 text-white/60" /> Details
                  </button>

                  <button
                    onClick={() => handleOpenAttendance(s)}
                    className="py-1.5 px-2 bg-emerald-600/20 hover:bg-emerald-600/40 text-emerald-300 text-[10px] uppercase tracking-widest font-bold border border-emerald-500/40 flex items-center justify-center gap-1"
                    title="View Automatic Biometric Attendance"
                  >
                    <CheckCircle2 className="w-3 h-3 text-emerald-400" /> Attendance
                  </button>

                  {s.status === "COMPLETED" && (
                    <>
                      <Link
                        to={`/app/reports?session=${s.session_code}`}
                        className="px-2.5 py-1.5 bg-blue-600/20 hover:bg-blue-600/40 border border-blue-500/40 text-blue-300 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1"
                      >
                        <FileText className="w-3 h-3" /> Report
                      </Link>
                      <Link
                        to={`/app/alerts?session=${s.session_code}`}
                        className="px-2.5 py-1.5 bg-slate-700/30 hover:bg-slate-700/50 border border-slate-500/40 text-slate-300 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1"
                      >
                        <AlertTriangle className="w-3 h-3" /> Alerts
                      </Link>
                    </>
                  )}

                  {/* Reassign allowed ONLY for eligible SCHEDULED sessions needing duty assignment */}
                  {canReassign && (
                    <button
                      onClick={() => {
                        setReassignSession(s);
                        setReassignInvigilatorId("");
                        setReassignReason("");
                      }}
                      className={`px-3 py-1.5 text-[10px] uppercase tracking-widest font-bold border flex items-center gap-1 ${
                        isDeclined
                          ? "bg-red-600/30 hover:bg-red-600/50 border-red-500 text-white"
                          : isExpired
                          ? "bg-amber-600/30 hover:bg-amber-600/50 border-amber-500 text-amber-100"
                          : "bg-blue-600/20 hover:bg-blue-600/30 border-blue-500/40 text-blue-300"
                      }`}
                    >
                      <UserCog className="w-3 h-3" /> Reassign
                    </button>
                  )}

                  {/* Edit and Cancel ONLY for SCHEDULED sessions */}
                  {isScheduled && (
                    <>
                      <button
                        onClick={() => openEditScheduleModal(s)}
                        className="px-2.5 py-1.5 bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/40 text-emerald-300 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1"
                        title="Edit examination schedule"
                      >
                        <CalendarClock className="w-3 h-3" /> Edit
                      </button>
                      <button
                        onClick={() => {
                          setCancelTarget(s);
                          setCancelReason("");
                        }}
                        className="p-1.5 text-white/40 hover:text-red-400 border border-white/10 hover:border-red-500/40"
                        title="Cancel session"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* ======================================================================
          CREATE GROUP SESSION WIZARD MODAL
      ====================================================================== */}
      {showCreateModal &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Schedule Group Examination Session"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setShowCreateModal(false);
            }}
          >
            <div className="glass-panel w-full max-w-2xl p-6 border-white/20 max-h-[85vh] flex flex-col shadow-2xl relative">
              <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
              <div>
                <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                  <CalendarClock className="w-4 h-4 text-blue-400" /> Schedule Group Examination Session
                </h3>
                <p className="text-[10px] text-white/40 font-mono tracking-widest uppercase mt-0.5">
                  Step {wizardStep} of 4:{" "}
                  {wizardStep === 1
                    ? "Select Examination & Title"
                    : wizardStep === 2
                    ? "Select Student Participants"
                    : wizardStep === 3
                    ? "Schedule, Duration & Location"
                    : "Assign Primary Invigilator & Confirm"}
                </p>
              </div>
              <button onClick={() => setShowCreateModal(false)} className="text-white/40 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Wizard Body */}
            <div className="flex-1 overflow-y-auto py-4 space-y-4">
              {/* STEP 1: Course & Title */}
              {wizardStep === 1 && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                      Subject / Course *
                    </label>
                    <select
                      value={selectedCourseId}
                      onChange={(e) => {
                        const cid = e.target.value;
                        setSelectedCourseId(cid);
                        setSelectedExamId("");
                        const course = courses.find((c) => c.id === cid);
                        if (course && !sessionTitle) {
                          setSessionTitle(`${course.code} - ${course.name} Examination`);
                        }
                      }}
                      className={inputStyle}
                    >
                      <option value="">-- Choose course / subject --</option>
                      {courses.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.code} · {c.name} ({c.department})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                      Examination &amp; Session Title *
                    </label>
                    <input
                      value={sessionTitle}
                      onChange={(e) => setSessionTitle(e.target.value)}
                      placeholder="e.g. CS-301 Operating Systems - Final Examination"
                      className={inputStyle}
                    />
                  </div>

                  {exams.length > 0 && (
                    <div className="pt-2 border-t border-white/10">
                      <label className="block text-[10px] uppercase font-mono tracking-widest text-white/50 mb-1">
                        Or Link Existing Examination (Optional)
                      </label>
                      <select
                        value={selectedExamId}
                        onChange={(e) => {
                          const eid = e.target.value;
                          setSelectedExamId(eid);
                          if (eid) {
                            setSelectedCourseId("");
                            const ex = exams.find((x) => x.id === eid);
                            if (ex && !sessionTitle) {
                              setSessionTitle(`${ex.course_code} - ${ex.title}`);
                            }
                          }
                        }}
                        className={`${inputStyle} text-white/80`}
                      >
                        <option value="">-- Or link existing exam --</option>
                        {exams.map((ex) => (
                          <option key={ex.id} value={ex.id}>
                            {ex.course_code} · {ex.title} ({ex.duration_minutes} mins)
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                </div>
              )}

              {/* STEP 2: Student & Roster Selection (Batch Selection or Individual) */}
              {wizardStep === 2 && (
                <div className="space-y-4">
                  {/* Mode Selector */}
                  <div className="flex border border-white/20 bg-black/40 p-1 rounded gap-1 text-xs font-mono">
                    <button
                      type="button"
                      onClick={() => {
                        setSelectionMode("BATCH");
                        if (universityRoster?.students) {
                          setSelectedStudentIds(universityRoster.students.map((st) => st.id));
                        }
                      }}
                      className={`flex-1 py-1.5 px-3 text-center transition-colors uppercase tracking-wider font-semibold ${
                        selectionMode === "BATCH"
                          ? "bg-blue-600 text-white shadow-sm"
                          : "text-white/60 hover:text-white hover:bg-white/5"
                      }`}
                    >
                      University Batch Roster (SP23 / BCS / C)
                    </button>
                    <button
                      type="button"
                      onClick={() => setSelectionMode("INDIVIDUAL")}
                      className={`flex-1 py-1.5 px-3 text-center transition-colors uppercase tracking-wider font-semibold ${
                        selectionMode === "INDIVIDUAL"
                          ? "bg-blue-600 text-white shadow-sm"
                          : "text-white/60 hover:text-white hover:bg-white/5"
                      }`}
                    >
                      Individual Directory Search
                    </button>
                  </div>

                  {selectionMode === "BATCH" ? (
                    <div className="space-y-3 font-mono">
                      {/* Academic Hierarchy Dropdowns */}
                      <div className="grid grid-cols-3 gap-2">
                        <div>
                          <label className="block text-[10px] text-white/50 uppercase tracking-widest mb-1">
                            Select Batch *
                          </label>
                          <select
                            value={selectedBatchCode}
                            onChange={(e) => handleBatchChange(e.target.value)}
                            className={inputStyle}
                          >
                            {universityBatches.length > 0 ? (
                              universityBatches.map((b) => (
                                <option key={b.id} value={b.batch_code}>
                                  {b.batch_code} ({b.name})
                                </option>
                              ))
                            ) : (
                              <option value="SP23">SP23 (Spring 2023)</option>
                            )}
                          </select>
                        </div>
                        <div>
                          <label className="block text-[10px] text-white/50 uppercase tracking-widest mb-1">
                            Select Program *
                          </label>
                          <select
                            value={selectedProgramCode}
                            onChange={(e) => handleProgramChange(e.target.value)}
                            className={inputStyle}
                          >
                            {universityPrograms.length > 0 ? (
                              universityPrograms.map((p) => (
                                <option key={p.id} value={p.program_code}>
                                  {p.program_code} ({p.department})
                                </option>
                              ))
                            ) : (
                              <option value="BCS">BCS (Computer Science)</option>
                            )}
                          </select>
                        </div>
                        <div>
                          <label className="block text-[10px] text-white/50 uppercase tracking-widest mb-1">
                            Select Section *
                          </label>
                          <select
                            value={selectedSectionCode}
                            onChange={(e) => handleSectionChange(e.target.value)}
                            className={inputStyle}
                          >
                            {universitySections.length > 0 ? (
                              universitySections.map((s) => (
                                <option key={s.id} value={s.section_code}>
                                  Section {s.section_code}
                                </option>
                              ))
                            ) : (
                              <option value="C">Section C</option>
                            )}
                          </select>
                        </div>
                      </div>

                      {/* Roster Readiness KPI Card */}
                      <div className="p-3 bg-blue-500/10 border border-blue-500/30 rounded text-xs flex items-center justify-between">
                        <div>
                          <span className="text-white/60">Total Students: </span>
                          <strong className="text-white font-bold">{universityRoster?.total_students ?? 3}</strong>
                        </div>
                        <div>
                          <span className="text-white/60">Facial Profiles Enrolled: </span>
                          <strong className="text-emerald-400 font-bold">{universityRoster?.face_enrolled_count ?? 3}</strong>
                        </div>
                        <div>
                          <span className="text-white/60">Enrollment Pending/Failed: </span>
                          <strong className="text-amber-400 font-bold">{universityRoster?.pending_count ?? 0}</strong>
                        </div>
                      </div>

                      {/* Roster Candidate List */}
                      <div className="border border-white/10 rounded divide-y divide-white/5 max-h-56 overflow-y-auto">
                        {rosterLoading ? (
                          <div className="p-4 text-center text-white/50 text-xs">Loading authorized section roster...</div>
                        ) : (
                          (universityRoster?.students || []).map((st) => {
                            const isSelected = selectedStudentIds.includes(st.id);
                            return (
                              <div
                                key={st.id}
                                onClick={() => {
                                  if (isSelected) {
                                    setSelectedStudentIds(selectedStudentIds.filter((id) => id !== st.id));
                                  } else {
                                    setSelectedStudentIds([...selectedStudentIds, st.id]);
                                  }
                                }}
                                className={`p-2.5 flex items-center justify-between cursor-pointer transition-colors text-xs ${
                                  isSelected ? "bg-blue-600/20 text-white" : "hover:bg-white/5 text-white/70"
                                }`}
                              >
                                <div className="flex items-center gap-3">
                                  <input
                                    type="checkbox"
                                    checked={isSelected}
                                    onChange={() => {}}
                                    className="rounded border-white/30"
                                  />
                                  <div>
                                    <div className="font-bold text-white flex items-center gap-2">
                                      <span>{st.full_name}</span>
                                      <span className="text-blue-400 font-mono text-[11px] font-semibold">
                                        ({st.roll_number})
                                      </span>
                                    </div>
                                    <div className="text-[10px] text-white/40">
                                      Batch {selectedBatchCode} · {selectedProgramCode} · Section {selectedSectionCode}
                                    </div>
                                  </div>
                                </div>
                                <div className="flex items-center gap-2">
                                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                                    FACIAL PROFILE ENROLLED ({st.template_count || 3} TEMPLATES)
                                  </span>
                                </div>
                              </div>
                            );
                          })
                        )}
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-3 font-mono">
                      <div className="flex items-center justify-between text-xs font-mono">
                        <span className="text-white/80">
                          Selected:{" "}
                          <strong className="text-blue-400 font-bold">{selectedStudentIds.length}</strong> students
                        </span>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={selectAllFiltered}
                            className="px-2 py-1 bg-white/5 border border-white/20 text-[10px] text-white/70 hover:text-white uppercase"
                          >
                            Select All
                          </button>
                          <button
                            type="button"
                            onClick={clearSelection}
                            className="px-2 py-1 bg-white/5 border border-white/20 text-[10px] text-white/70 hover:text-white uppercase"
                          >
                            Clear
                          </button>
                        </div>
                      </div>

                      <div className="relative">
                        <Search className="w-4 h-4 absolute left-3 top-2.5 text-white/30" />
                        <input
                          value={studentSearch}
                          onChange={(e) => setStudentSearch(e.target.value)}
                          placeholder="Filter students by name, ID number, or program..."
                          className={`${inputStyle} pl-9`}
                        />
                      </div>

                      <div className="max-h-64 overflow-y-auto border border-white/10 divide-y divide-white/5">
                        {filteredStudents.map((st) => {
                          const isSelected = selectedStudentIds.includes(st.id);
                          return (
                            <div
                              key={st.id}
                              onClick={() => toggleStudent(st.id)}
                              className={`p-2.5 flex items-center justify-between cursor-pointer transition-colors text-xs font-mono ${
                                isSelected ? "bg-blue-600/20 text-white" : "hover:bg-white/5 text-white/70"
                              }`}
                            >
                              <div className="flex items-center gap-3">
                                <input
                                  type="checkbox"
                                  checked={isSelected}
                                  onChange={() => {}} // handled by parent onClick
                                  className="rounded border-white/30"
                                />
                                <div>
                                  <div className="font-bold">{st.full_name}</div>
                                  <div className="text-[10px] text-white/40">
                                    {st.student_number} · {st.department} · {st.program}
                                  </div>
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* STEP 3: Timing, Scheduling & Location (NP-BUG-11) */}
              {wizardStep === 3 && (
                <div className="space-y-4 font-mono">
                  <div className="p-3 bg-blue-500/10 border border-blue-500/30 text-xs text-blue-300 flex items-center justify-between">
                    <span>Configure exact examination date, window and location:</span>
                    {scheduledStart && scheduledEnd && !isNaN(new Date(scheduledStart).getTime()) && !isNaN(new Date(scheduledEnd).getTime()) && (
                      <span className="font-bold text-emerald-400">
                        Duration: {Math.max(0, Math.round((new Date(scheduledEnd).getTime() - new Date(scheduledStart).getTime()) / 60000))} mins
                      </span>
                    )}
                  </div>

                  {/* Date, Start Time, End Time Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                        Examination Date *
                      </label>
                      <input
                        type="date"
                        value={sessionDate}
                        onChange={(e) => {
                          setSessionDate(e.target.value);
                          if (!sessionEndDate || !isOvernight) {
                            setSessionEndDate(e.target.value);
                          }
                        }}
                        className={`${inputStyle} scheme-dark`}
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                        Start Time *
                      </label>
                      <input
                        type="time"
                        value={sessionStartTime}
                        onChange={(e) => {
                          setSessionStartTime(e.target.value);
                          if (e.target.value && selectedExamId) {
                            const exam = exams.find((x) => x.id === selectedExamId);
                            const dur = exam?.duration_minutes || 90;
                            const [h, m] = e.target.value.split(":").map(Number);
                            const endTotal = h * 60 + m + dur;
                            const endH = String(Math.floor(endTotal / 60) % 24).padStart(2, "0");
                            const endM = String(endTotal % 60).padStart(2, "0");
                            setSessionEndTime(`${endH}:${endM}`);
                            if (endTotal >= 24 * 60) {
                              setIsOvernight(true);
                              const nextDay = new Date(sessionDate || new Date());
                              nextDay.setDate(nextDay.getDate() + 1);
                              setSessionEndDate(nextDay.toISOString().split("T")[0]);
                            }
                          }
                        }}
                        className={`${inputStyle} scheme-dark`}
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                        End Time *
                      </label>
                      <input
                        type="time"
                        value={sessionEndTime}
                        onChange={(e) => setSessionEndTime(e.target.value)}
                        className={`${inputStyle} scheme-dark`}
                      />
                    </div>
                  </div>

                  {/* Overnight & Time Zone */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-center">
                    <div>
                      <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                        Institutional Time Zone
                      </label>
                      <select
                        value={timeZone}
                        onChange={(e) => setTimeZone(e.target.value)}
                        className={inputStyle}
                      >
                        <option value="UTC">UTC (Universal Coordinated Time)</option>
                        <option value="Asia/Karachi">Asia/Karachi (PKT, UTC+5)</option>
                        <option value="America/New_York">America/New_York (EST, UTC-5)</option>
                        <option value="Europe/London">Europe/London (GMT/BST, UTC+0)</option>
                      </select>
                    </div>

                    <div className="pt-2">
                      <label className="flex items-center gap-2 cursor-pointer text-xs text-white/80">
                        <input
                          type="checkbox"
                          checked={isOvernight}
                          onChange={(e) => {
                            setIsOvernight(e.target.checked);
                            if (e.target.checked && !sessionEndDate && sessionDate) {
                              const nextDay = new Date(sessionDate);
                              nextDay.setDate(nextDay.getDate() + 1);
                              setSessionEndDate(nextDay.toISOString().split("T")[0]);
                            }
                          }}
                          className="rounded border-white/30"
                        />
                        <span>Overnight session (spans past midnight)</span>
                      </label>
                      {isOvernight && (
                        <div className="mt-2">
                          <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                            End Date *
                          </label>
                          <input
                            type="date"
                            value={sessionEndDate}
                            onChange={(e) => setSessionEndDate(e.target.value)}
                            className={`${inputStyle} scheme-dark`}
                          />
                        </div>
                      )}
                    </div>
                  </div>

                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      Room / Examination Hall (Optional)
                    </label>
                    <input
                      value={roomLocation}
                      onChange={(e) => setRoomLocation(e.target.value)}
                      placeholder="e.g. Hall A, Lab 3, or Online SFU Video"
                      className={inputStyle}
                    />
                  </div>

                  {/* Validation warning */}
                  {scheduledStart && scheduledEnd && new Date(scheduledEnd) <= new Date(scheduledStart) && (
                    <div className="p-3 bg-red-500/20 border border-red-500 text-xs text-red-200 font-bold">
                      ⚠ Invalid Schedule: Scheduled end time must be later than scheduled start time.
                    </div>
                  )}

                  {/* Conflict Check Output */}
                  {checkingConflicts && (
                    <div className="p-2 text-xs font-mono text-blue-400 animate-pulse">
                      Checking scheduling availability...
                    </div>
                  )}

                  {conflicts && conflicts.has_conflicts && (
                    <div className="p-3 bg-red-500/20 border border-red-500 text-xs text-red-200 space-y-1 font-mono">
                      <div className="font-bold flex items-center gap-1.5 text-red-300">
                        <ShieldAlert className="w-4 h-4 text-red-400" /> Scheduling Conflicts Detected:
                      </div>
                      {conflicts.student_conflicts.map((c, i) => (
                        <div key={i} className="text-[11px]">
                          • Student <strong>{c.student_name}</strong> ({c.student_number}) is in overlapping session{" "}
                          <strong>{c.conflicting_session_code}</strong> ({fmt(c.conflict_start)} - {fmt(c.conflict_end)})
                        </div>
                      ))}
                      {conflicts.invigilator_conflict && (
                        <div className="text-[11px] text-yellow-300">
                          • Invigilator <strong>{conflicts.invigilator_conflict.invigilator_name}</strong> is already
                          assigned to session <strong>{conflicts.invigilator_conflict.conflicting_session_code}</strong>.
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* STEP 4: Invigilator & Confirmation */}
              {wizardStep === 4 && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                      Assign Primary Invigilator *
                    </label>
                    <select
                      value={selectedInvigilatorId}
                      onChange={(e) => setSelectedInvigilatorId(e.target.value)}
                      className={inputStyle}
                    >
                      <option value="">-- Choose active invigilator --</option>
                      {invigilators.map((inv) => (
                        <option key={inv.id} value={inv.id}>
                          {inv.full_name} ({inv.staff_number}) · {inv.department}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* Summary Box */}
                  <div className="p-4 bg-white/5 border border-white/10 space-y-2 text-xs font-mono">
                    <div className="text-[10px] uppercase font-bold text-white/40 tracking-widest pb-1 border-b border-white/10">
                      Confirmation Summary of Examination &amp; Schedule
                    </div>
                    <div>
                      <span className="text-white/40">Subject / Course:</span>{" "}
                      <strong className="text-white">
                        {courses.find((c) => c.id === selectedCourseId)?.code ||
                          exams.find((x) => x.id === selectedExamId)?.course_code ||
                          "N/A"}{" "}
                        ({courses.find((c) => c.id === selectedCourseId)?.name ||
                          exams.find((x) => x.id === selectedExamId)?.title ||
                          "N/A"})
                      </strong>
                    </div>
                    <div>
                      <span className="text-white/40">Examination Title:</span>{" "}
                      <strong className="text-white">{sessionTitle}</strong>
                    </div>
                    <div>
                      <span className="text-white/40">Scheduled Window:</span>{" "}
                      <strong className="text-emerald-400">
                        {fmt(scheduledStart)} to {fmt(scheduledEnd)} ({timeZone})
                      </strong>
                    </div>
                    <div>
                      <span className="text-white/40">Student Participants:</span>{" "}
                      <strong className="text-blue-400">{selectedStudentIds.length}</strong> students enrolled
                      {selectionMode === "BATCH" && universityRoster?.students && (
                        <div className="mt-1.5 pl-2 border-l-2 border-blue-500/40 text-[11px] text-white/70 space-y-0.5">
                          <div className="text-[10px] uppercase tracking-wider text-white/50 mb-1">
                            Snapshot: Batch {selectedBatchCode} · {selectedProgramCode} · Section {selectedSectionCode}
                          </div>
                          {universityRoster.students.map((st) => (
                            <div key={st.id} className="text-[11px] text-emerald-400 flex items-center justify-between">
                              <span>• {st.full_name} ({st.roll_number})</span>
                              <span className="text-[9px] text-emerald-300 uppercase font-mono">Biometrics Enrolled</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    <div>
                      <span className="text-white/40">Assigned Invigilator:</span>{" "}
                      <strong className="text-emerald-400">
                        {invigilators.find((i) => i.id === selectedInvigilatorId)?.full_name || "None selected"}
                      </strong>
                    </div>
                    {roomLocation && (
                      <div>
                        <span className="text-white/40">Room / Location:</span>{" "}
                        <strong className="text-white/80">{roomLocation}</strong>
                      </div>
                    )}
                    <div className="pt-2 text-[10px] text-yellow-300">
                      Note: Initial assignment status will be <strong>PENDING</strong>. The invigilator must accept the
                      assignment before they are granted session monitoring access.
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Wizard Navigation Footer */}
            <div className="pt-3 border-t border-white/10 flex items-center justify-between shrink-0">
              <button
                type="button"
                disabled={wizardStep === 1}
                onClick={() => setWizardStep((prev) => prev - 1)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white disabled:opacity-20"
              >
                Back
              </button>

              {wizardStep < 4 ? (
                <button
                  type="button"
                  disabled={
                    (wizardStep === 1 && ((!selectedCourseId && !selectedExamId) || !sessionTitle.trim())) ||
                    (wizardStep === 2 && selectedStudentIds.length === 0) ||
                    (wizardStep === 3 && (!scheduledStart || !scheduledEnd || (new Date(scheduledEnd) <= new Date(scheduledStart))))
                  }
                  onClick={() => setWizardStep((prev) => prev + 1)}
                  className="px-4 py-2 bg-blue-600/30 border border-blue-500 text-xs uppercase tracking-widest text-white font-bold hover:bg-blue-600/50 disabled:opacity-30"
                >
                  Next Step
                </button>
              ) : (
                <button
                  type="button"
                  disabled={creating || !selectedInvigilatorId}
                  onClick={handleCreateGroupSession}
                  className="px-6 py-2 bg-emerald-600/30 border border-emerald-500 text-white text-xs uppercase tracking-widest font-bold hover:bg-emerald-600/50 flex items-center gap-2 disabled:opacity-30"
                >
                  {creating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
                  Schedule & Assign
                </button>
              )}
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* ======================================================================
          REASSIGNMENT MODAL
      ====================================================================== */}
      {reassignSession &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Reassign Examination Invigilator"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setReassignSession(null);
            }}
          >
            <div className="glass-panel w-full max-w-lg p-6 border-white/20 space-y-4 shadow-2xl relative">
              <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                <UserCog className="w-4 h-4 text-blue-400" /> Reassign Examination Invigilator
              </h3>
              <button onClick={() => setReassignSession(null)} className="text-white/40 hover:text-white">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="text-xs font-mono space-y-1.5 p-3 bg-white/5 border border-white/10">
              <div>
                <span className="text-white/40">Session:</span> {reassignSession.session_code} -{" "}
                {reassignSession.title}
              </div>
              <div>
                <span className="text-white/40">Current Invigilator:</span>{" "}
                <span className="text-red-300 font-bold">{reassignSession.primary_invigilator_name}</span> (
                {reassignSession.assignment_status})
              </div>
              {reassignSession.decline_reason && (
                <div className="text-red-300">
                  <span className="text-white/40">Decline Reason:</span> {reassignSession.decline_reason}
                </div>
              )}
              <div>
                <span className="text-white/40">Scheduled Time:</span> {fmt(reassignSession.scheduled_start)} -{" "}
                {fmt(reassignSession.scheduled_end)}
              </div>
            </div>

            <div>
              <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                Select New Primary Invigilator *
              </label>
              <select
                value={reassignInvigilatorId}
                onChange={(e) => setReassignInvigilatorId(e.target.value)}
                className={inputStyle}
              >
                <option value="">-- Choose active invigilator --</option>
                {invigilators
                  .filter((i) => i.id !== reassignSession.primary_invigilator_id)
                  .map((inv) => (
                    <option key={inv.id} value={inv.id}>
                      {inv.full_name} ({inv.staff_number}) · {inv.department}
                    </option>
                  ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                Reassignment Reason / Administrative Note
              </label>
              <textarea
                value={reassignReason}
                onChange={(e) => setReassignReason(e.target.value)}
                placeholder="Optional reason for audit trail..."
                rows={2}
                className={inputStyle}
              />
            </div>

            <div className="pt-2 border-t border-white/10 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setReassignSession(null)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={reassigning || !reassignInvigilatorId}
                onClick={handleReassign}
                className="px-5 py-2 bg-blue-600/30 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold hover:bg-blue-600/50 flex items-center gap-2 disabled:opacity-30"
              >
                {reassigning ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <UserCheck className="w-3.5 h-3.5" />}
                Confirm Reassignment
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* ======================================================================
          CANCEL SESSION MODAL
      ====================================================================== */}
      {cancelTarget &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Cancel Examination Session"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setCancelTarget(null);
            }}
          >
            <div className="glass-panel w-full max-w-md p-6 border-white/20 space-y-4 shadow-2xl relative">
              <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                <XCircle className="w-4 h-4 text-red-400" /> Cancel Examination Session
              </h3>
              <p className="text-xs text-white/70 font-mono">
                Are you sure you want to cancel session <strong>{cancelTarget.session_code}</strong>?
              </p>
              <div>
                <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                  Cancellation Reason
                </label>
                <input
                  value={cancelReason}
                  onChange={(e) => setCancelReason(e.target.value)}
                  placeholder="e.g. Rescheduled by university examinations board"
                  className={inputStyle}
                />
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setCancelTarget(null)}
                  className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
                >
                  Dismiss
                </button>
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={handleCancelSession}
                  className="px-5 py-2 bg-red-600/30 border border-red-500 text-white text-xs uppercase tracking-widest font-bold hover:bg-red-600/50 disabled:opacity-30"
                >
                  {cancelling ? "Cancelling..." : "Confirm Cancellation"}
                </button>
              </div>
            </div>
          </div>,
          document.body
        )}

      {/* ======================================================================
          VIEW DETAILS & PARTICIPANTS MODAL
      ====================================================================== */}
      {viewSession &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Session Details"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setViewSession(null);
            }}
          >
            <div className="glass-panel w-full max-w-2xl p-6 border-white/20 max-h-[85vh] flex flex-col shadow-2xl relative">
              <div className="flex items-center justify-between pb-3 border-b border-white/10 shrink-0">
                <div>
                  <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                    <FileText className="w-4 h-4 text-blue-400" /> Session Details: {viewSession.session_code}
                  </h3>
                  <p className="text-[10px] text-white/40 font-mono tracking-widest uppercase mt-0.5">
                    {viewSession.course_code} · {viewSession.exam_title}
                  </p>
                </div>
                <button onClick={() => setViewSession(null)} className="text-white/40 hover:text-white">
                  <X className="w-5 h-5" />
                </button>
              </div>

            <div className="flex-1 overflow-y-auto py-4 space-y-4">
              <div className="grid grid-cols-2 gap-3 p-3 bg-white/5 border border-white/10 text-xs font-mono">
                <div>
                  <span className="text-white/40">Title:</span> {viewSession.title}
                </div>
                <div>
                  <span className="text-white/40">Status:</span> {viewSession.status}
                </div>
                <div>
                  <span className="text-white/40">Scheduled Start:</span> {fmt(viewSession.scheduled_start)}
                </div>
                <div>
                  <span className="text-white/40">Scheduled End:</span> {fmt(viewSession.scheduled_end)}
                </div>
                <div>
                  <span className="text-white/40">Time Zone:</span>{" "}
                  <strong className="text-emerald-400">{viewSession.timezone || "UTC"}</strong>
                </div>
                <div>
                  <span className="text-white/40">Room / Location:</span>{" "}
                  <span className="text-white/80">{viewSession.room_location || "Not specified"}</span>
                </div>
                <div>
                  <span className="text-white/40">Assigned Invigilator:</span>{" "}
                  <strong className="text-blue-300">{viewSession.primary_invigilator_name}</strong>
                </div>
                <div>
                  <span className="text-white/40">Assignment Status:</span>{" "}
                  <span
                    className={`font-bold ${
                      viewSession.assignment_status === "ACCEPTED"
                        ? "text-emerald-400"
                        : viewSession.assignment_status === "DECLINED"
                        ? "text-red-400"
                        : "text-yellow-400"
                    }`}
                  >
                    {viewSession.assignment_status}
                  </span>
                </div>
                {viewSession.decline_reason && (
                  <div className="col-span-2 text-red-300">
                    <span className="text-white/40">Decline Reason:</span> {viewSession.decline_reason}
                  </div>
                )}
              </div>

              {/* Participants Roster */}
              <div>
                <h4 className="text-xs font-bold uppercase tracking-widest text-white/70 mb-2 flex items-center gap-2">
                  <Users className="w-3.5 h-3.5 text-blue-400" /> Enrolled Student Participants (
                  {viewSession.participants?.length || viewSession.participant_count})
                </h4>
                <div className="max-h-56 overflow-y-auto border border-white/10 divide-y divide-white/5">
                  {(viewSession.participants || []).map((p) => (
                    <div key={p.id} className="p-2.5 flex items-center justify-between text-xs font-mono">
                      <div>
                        <div className="font-bold text-white">{p.student_name}</div>
                        <div className="text-[10px] text-white/40">{p.student_number}</div>
                      </div>
                      <span className="px-2 py-0.5 text-[9px] uppercase border border-white/20 text-white/60">
                        {p.attendance_status}
                      </span>
                    </div>
                  ))}
                  {(!viewSession.participants || viewSession.participants.length === 0) && (
                    <div className="p-4 text-center text-white/30 text-xs font-mono">
                      {viewSession.participant_count} student records enrolled in this session.
                    </div>
                  )}
                </div>
              </div>

              {/* Assignment Audit History */}
              {viewSession.history && viewSession.history.length > 0 && (
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-widest text-white/70 mb-2">
                    Assignment History Audit Trail
                  </h4>
                  <div className="space-y-1.5 text-xs font-mono">
                    {viewSession.history.map((h) => (
                      <div key={h.id} className="p-2 bg-white/5 border border-white/5 flex items-center justify-between">
                        <div>
                          <span className="font-bold text-white">{h.invigilator_name}</span>{" "}
                          <span className="text-white/40">({h.status})</span>
                          {h.decline_reason && (
                            <span className="text-red-300 ml-2">Reason: {h.decline_reason}</span>
                          )}
                        </div>
                        <span className="text-[10px] text-white/40">{fmt(h.created_at)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="pt-3 border-t border-white/10 flex justify-end gap-3">
              {viewSession.status === "SCHEDULED" && (
                <button
                  onClick={() => {
                    const target = viewSession;
                    setViewSession(null);
                    openEditScheduleModal(target);
                  }}
                  className="px-4 py-2 bg-emerald-600/30 border border-emerald-500 text-xs uppercase tracking-widest text-emerald-300 hover:bg-emerald-600/50 flex items-center gap-1.5"
                >
                  <CalendarClock className="w-3.5 h-3.5" /> Edit Schedule
                </button>
              )}
              <button
                onClick={() => {
                  const target = viewSession;
                  setViewSession(null);
                  handleOpenAttendance(target);
                }}
                className="px-4 py-2 bg-emerald-600/30 border border-emerald-500 text-xs uppercase tracking-widest text-emerald-300 hover:bg-emerald-600/50 flex items-center gap-1.5"
              >
                <CheckCircle2 className="w-3.5 h-3.5" /> View Attendance
              </button>
              <button
                onClick={() => setViewSession(null)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* ======================================================================
          AUTOMATIC BIOMETRIC ATTENDANCE MODAL (NP-FEATURE-21)
      ====================================================================== */}
      {attendanceSession &&
        createPortal(
          <div
            onClick={(e) => {
              if (e.target === e.currentTarget && !manualReviewStudent) setAttendanceSession(null);
            }}
            className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto"
          >
            <div
              className="bg-[#0b0f19] border border-white/20 p-6 max-w-4xl w-full my-8 space-y-5 text-white font-mono shadow-2xl relative"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="flex items-start justify-between border-b border-white/10 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                    <h3 className="text-base font-bold uppercase tracking-wider text-white">
                      Exam Session Attendance
                    </h3>
                    <span className="px-2 py-0.5 text-[10px] font-bold uppercase bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                      {attendanceSummary?.session_status || attendanceSession.status}
                    </span>
                  </div>
                  <p className="text-xs text-white/50 mt-1">
                    {attendanceSession.exam_title || attendanceSession.title} · Session Code:{" "}
                    <strong className="text-white/80">{attendanceSession.session_code}</strong>
                  </p>
                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-white/40 mt-1.5">
                    <span>Batch: <strong className="text-white/70">SP23</strong></span>
                    <span>Program: <strong className="text-white/70">BCS</strong></span>
                    <span>Section: <strong className="text-white/70">C</strong></span>
                    <span>Invigilator: <strong className="text-blue-300">{attendanceSession.primary_invigilator_name}</strong></span>
                    <span>Date: <strong className="text-white/70">{fmt(attendanceSession.scheduled_start)}</strong></span>
                  </div>
                </div>
                <button
                  onClick={() => setAttendanceSession(null)}
                  className="text-white/40 hover:text-white p-1"
                  title="Close Attendance View"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {attendanceLoading ? (
                <div className="py-16 text-center text-white/50 text-xs font-mono space-y-2">
                  <RefreshCw className="w-6 h-6 animate-spin mx-auto text-emerald-400" />
                  <p>Loading session attendance records...</p>
                </div>
              ) : attendanceSummary ? (
                <>
                  {/* Summary KPI Cards */}
                  <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-2">
                    <div className="p-2.5 bg-white/5 border border-white/10 text-center">
                      <div className="text-[10px] uppercase text-white/40">Registered</div>
                      <div className="text-lg font-bold text-white mt-0.5">{attendanceSummary.total_registered}</div>
                    </div>
                    <div className="p-2.5 bg-emerald-500/10 border border-emerald-500/30 text-center">
                      <div className="text-[10px] uppercase text-emerald-400">Present</div>
                      <div className="text-lg font-bold text-emerald-300 mt-0.5">{attendanceSummary.present_count}</div>
                    </div>
                    <div className="p-2.5 bg-red-500/10 border border-red-500/30 text-center">
                      <div className="text-[10px] uppercase text-red-400">Absent</div>
                      <div className="text-lg font-bold text-red-300 mt-0.5">{attendanceSummary.absent_count}</div>
                    </div>
                    <div className="p-2.5 bg-amber-500/10 border border-amber-500/30 text-center">
                      <div className="text-[10px] uppercase text-amber-400">Pending</div>
                      <div className="text-lg font-bold text-amber-300 mt-0.5">{attendanceSummary.pending_count}</div>
                    </div>
                    <div className="p-2.5 bg-purple-500/10 border border-purple-500/30 text-center">
                      <div className="text-[10px] uppercase text-purple-400">Review Req.</div>
                      <div className="text-lg font-bold text-purple-300 mt-0.5">{attendanceSummary.review_required_count}</div>
                    </div>
                    <div className="p-2.5 bg-blue-500/10 border border-blue-500/30 text-center">
                      <div className="text-[10px] uppercase text-blue-400">Attendance %</div>
                      <div className="text-lg font-bold text-blue-300 mt-0.5">{attendanceSummary.attendance_percentage}%</div>
                    </div>
                  </div>

                  {/* Filter Pills */}
                  <div className="flex items-center justify-between gap-2 flex-wrap text-xs pt-1">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-white/40 text-[11px] mr-1">Filter:</span>
                      {[
                        { key: "ALL", label: `All (${attendanceSummary.records?.length || 0})` },
                        { key: "PRESENT", label: `Present (${attendanceSummary.present_count})` },
                        { key: "ABSENT", label: `Absent (${attendanceSummary.absent_count})` },
                        { key: "PENDING_VERIFICATION", label: `Pending (${attendanceSummary.pending_count})` },
                        { key: "REVIEW_REQUIRED", label: `Review Required (${attendanceSummary.review_required_count})` },
                      ].map((tab) => (
                        <button
                          key={tab.key}
                          type="button"
                          onClick={() => setAttendanceFilter(tab.key)}
                          className={`px-2.5 py-1 text-[11px] uppercase border transition-all ${
                            attendanceFilter === tab.key
                              ? "bg-white/20 border-white text-white font-bold"
                              : "bg-white/5 border-white/10 text-white/50 hover:text-white"
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleOpenAttendance(attendanceSession)}
                      className="px-2.5 py-1 bg-white/5 hover:bg-white/10 border border-white/10 text-[11px] text-white/60 hover:text-white flex items-center gap-1"
                    >
                      <RefreshCw className="w-3 h-3" /> Refresh
                    </button>
                  </div>

                  {/* Student Table */}
                  <div className="border border-white/10 overflow-hidden">
                    <div className="max-h-72 overflow-y-auto">
                      <table className="w-full text-left text-xs font-mono">
                        <thead className="bg-white/5 text-white/60 uppercase text-[10px] tracking-wider border-b border-white/10 sticky top-0">
                          <tr>
                            <th className="p-2.5">Roll Number</th>
                            <th className="p-2.5">Student Name</th>
                            <th className="p-2.5">Verification</th>
                            <th className="p-2.5">Attendance</th>
                            <th className="p-2.5">First Verified</th>
                            <th className="p-2.5 text-right">Review Action</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/5">
                          {attendanceSummary.records
                            ?.filter((rec) => {
                              if (attendanceFilter === "ALL") return true;
                              return rec.attendance_status === attendanceFilter;
                            })
                            .map((rec) => {
                              const isPres = rec.attendance_status === "PRESENT";
                              const isAbs = rec.attendance_status === "ABSENT";
                              const isRev = rec.attendance_status === "REVIEW_REQUIRED";
                              const isPend = rec.attendance_status === "PENDING_VERIFICATION";
                              return (
                                <tr key={rec.attendance_id} className="hover:bg-white/[0.02]">
                                  <td className="p-2.5 font-bold text-white">{rec.canonical_roll_number}</td>
                                  <td className="p-2.5 text-white/90">{rec.student_name}</td>
                                  <td className="p-2.5 text-[11px]">
                                    {rec.verification_method === "ARCFACE_AUTOMATIC" ? (
                                      <span className="text-emerald-400 flex items-center gap-1">
                                        <CheckCircle2 className="w-3 h-3" /> ArcFace ({Math.round((rec.verification_confidence || 0) * 100)}%)
                                      </span>
                                    ) : rec.verification_method === "MANUAL_PROCTOR_OVERRIDE" ? (
                                      <span className="text-blue-300" title={rec.manual_review_reason || ""}>
                                        Manual Override
                                      </span>
                                    ) : (
                                      <span className="text-white/40">Unverified</span>
                                    )}
                                  </td>
                                  <td className="p-2.5">
                                    <span
                                      className={`px-2 py-0.5 text-[10px] uppercase font-bold border ${
                                        isPres
                                          ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
                                          : isAbs
                                          ? "bg-red-500/20 text-red-300 border-red-500/40"
                                          : isRev
                                          ? "bg-purple-500/20 text-purple-300 border-purple-500/40 animate-pulse"
                                          : isPend
                                          ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
                                          : "bg-white/10 text-white/60 border-white/20"
                                      }`}
                                    >
                                      {rec.attendance_status}
                                    </span>
                                  </td>
                                  <td className="p-2.5 text-white/50 text-[11px]">
                                    {rec.first_verified_at ? fmt(rec.first_verified_at) : "Not recorded"}
                                  </td>
                                  <td className="p-2.5 text-right">
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setManualReviewStudent(rec);
                                        setManualReviewStatus(rec.attendance_status === "PRESENT" ? "REVIEW_REQUIRED" : "PRESENT");
                                        setManualReviewReason("");
                                        setManualReviewError("");
                                      }}
                                      className="px-2 py-1 bg-white/5 hover:bg-white/15 border border-white/20 text-[10px] uppercase text-white/80 hover:text-white font-bold"
                                    >
                                      Review
                                    </button>
                                  </td>
                                </tr>
                              );
                            })}
                          {(!attendanceSummary.records || attendanceSummary.records.length === 0) && (
                            <tr>
                              <td colSpan={6} className="p-6 text-center text-white/30 text-xs">
                                No attendance records found for this examination session.
                              </td>
                            </tr>
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  {/* Manual Review Drawer / Form */}
                  {manualReviewStudent && (
                    <div className="p-4 bg-white/5 border border-white/20 space-y-3 rounded">
                      <div className="flex items-center justify-between border-b border-white/10 pb-2">
                        <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-400 flex items-center gap-1.5">
                          <UserCog className="w-3.5 h-3.5" /> Manual Attendance Override: {manualReviewStudent.student_name} ({manualReviewStudent.canonical_roll_number})
                        </h4>
                        <button
                          type="button"
                          onClick={() => setManualReviewStudent(null)}
                          className="text-white/40 hover:text-white text-xs"
                        >
                          ✕
                        </button>
                      </div>

                      {manualReviewError && (
                        <div className="p-2 bg-red-950/60 border border-red-700 text-red-200 text-xs flex items-center gap-1.5">
                          <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                          <span>{manualReviewError}</span>
                        </div>
                      )}

                      <form onSubmit={handleManualReviewSubmit} className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <div>
                          <label className="block text-[10px] uppercase tracking-wider text-white/50 mb-1">
                            New Attendance Status
                          </label>
                          <select
                            value={manualReviewStatus}
                            onChange={(e) => setManualReviewStatus(e.target.value)}
                            className={inputStyle}
                          >
                            <option value="PRESENT">PRESENT</option>
                            <option value="REVIEW_REQUIRED">REVIEW_REQUIRED</option>
                            <option value="ABSENT">ABSENT</option>
                          </select>
                        </div>
                        <div className="md:col-span-2">
                          <label className="block text-[10px] uppercase tracking-wider text-white/50 mb-1">
                            Mandatory Audit Reason (min 3 chars)
                          </label>
                          <div className="flex gap-2">
                            <input
                              type="text"
                              value={manualReviewReason}
                              onChange={(e) => setManualReviewReason(e.target.value)}
                              placeholder="e.g. Student physically present at Desk 4 verified by Invigilator ID card inspection"
                              className={inputStyle}
                              required
                            />
                            <button
                              type="submit"
                              disabled={manualReviewSubmitting}
                              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs uppercase font-bold shrink-0 flex items-center gap-1.5"
                            >
                              {manualReviewSubmitting ? <RefreshCw className="w-3 h-3 animate-spin" /> : <Check className="w-3 h-3" />}
                              Save Override
                            </button>
                          </div>
                        </div>
                      </form>
                    </div>
                  )}
                </>
              ) : null}

              {/* Modal Footer */}
              <div className="pt-3 border-t border-white/10 flex justify-end">
                <button
                  type="button"
                  onClick={() => setAttendanceSession(null)}
                  className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
                >
                  Close
                </button>
              </div>
            </div>
          </div>,
          document.body
        )}

      {/* ======================================================================
          EDIT EXAMINATION SESSION MODAL
      ====================================================================== */}
      {editScheduleSession &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Edit Examination Session"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setEditScheduleSession(null);
            }}
          >
            <form
              onSubmit={handleSaveSchedule}
              className="glass-panel w-full max-w-2xl p-6 border-white/20 space-y-4 shadow-2xl relative font-mono max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between pb-3 border-b border-white/10 sticky top-0 bg-black/90 backdrop-blur-md z-10 -mt-2 pt-2">
                <div>
                  <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                    <CalendarClock className="w-4 h-4 text-emerald-400" /> Edit Examination Session
                  </h3>
                  <p className="text-[10px] text-white/50 tracking-wider uppercase mt-0.5">
                    {editScheduleSession.session_code} · {editScheduleSession.course_code || "EXAM"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setEditScheduleSession(null)}
                  className="text-white/40 hover:text-white"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="space-y-4 text-xs">
                {/* Title */}
                <div>
                  <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                    Examination Title *
                  </label>
                  <input
                    type="text"
                    required
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    placeholder="e.g. CS101 - Introduction to Computing Midterm"
                    className={inputStyle}
                  />
                </div>

                {/* Date & Time Grid */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      Examination Date *
                    </label>
                    <input
                      type="date"
                      required
                      value={editDate}
                      onChange={(e) => setEditDate(e.target.value)}
                      className={`${inputStyle} scheme-dark`}
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      Start Time *
                    </label>
                    <input
                      type="time"
                      required
                      value={editStartTime}
                      onChange={(e) => setEditStartTime(e.target.value)}
                      className={`${inputStyle} scheme-dark`}
                    />
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      End Time *
                    </label>
                    <input
                      type="time"
                      required
                      value={editEndTime}
                      onChange={(e) => setEditEndTime(e.target.value)}
                      className={`${inputStyle} scheme-dark`}
                    />
                  </div>
                </div>

                {/* Overnight & Timezone */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-center">
                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      Institutional Timezone
                    </label>
                    <select
                      value={editTimezone}
                      onChange={(e) => setEditTimezone(e.target.value)}
                      className={inputStyle}
                    >
                      <option value="UTC">UTC (Universal Coordinated Time)</option>
                      <option value="Asia/Karachi">Asia/Karachi (PKT, UTC+5)</option>
                      <option value="America/New_York">America/New_York (EST, UTC-5)</option>
                      <option value="Europe/London">Europe/London (GMT/BST, UTC+0)</option>
                    </select>
                  </div>

                  <div className="pt-2">
                    <label className="flex items-center gap-2 cursor-pointer text-xs text-white/80">
                      <input
                        type="checkbox"
                        checked={editOvernight}
                        onChange={(e) => {
                          setEditOvernight(e.target.checked);
                          if (e.target.checked && !editEndDate && editDate) {
                            const nextDay = new Date(editDate);
                            nextDay.setDate(nextDay.getDate() + 1);
                            setEditEndDate(nextDay.toISOString().split("T")[0]);
                          }
                        }}
                        className="rounded border-white/30"
                      />
                      <span>Overnight session (ends next calendar day)</span>
                    </label>
                    {editOvernight && (
                      <div className="mt-2">
                        <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                          End Date *
                        </label>
                        <input
                          type="date"
                          value={editEndDate}
                          onChange={(e) => setEditEndDate(e.target.value)}
                          className={`${inputStyle} scheme-dark`}
                        />
                      </div>
                    )}
                  </div>
                </div>

                {/* Room Location & Invigilator */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      Room / Examination Hall Location
                    </label>
                    <input
                      value={editRoom}
                      onChange={(e) => setEditRoom(e.target.value)}
                      placeholder="e.g. Hall B, Online SFU, Lab 4"
                      className={inputStyle}
                    />
                  </div>

                  <div>
                    <label className="block text-[10px] uppercase tracking-widest text-white/70 mb-1">
                      Assigned Invigilator *
                    </label>
                    <select
                      value={editInvigilatorId}
                      onChange={(e) => setEditInvigilatorId(e.target.value)}
                      className={inputStyle}
                      required
                    >
                      <option value="">-- Select Invigilator --</option>
                      {invigilators.map((inv) => (
                        <option key={inv.id} value={inv.id}>
                          {inv.full_name} ({inv.staff_number || "Staff"}) · {inv.department || "Faculty"}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Enrolled Student Roster Section */}
                <div className="pt-2 border-t border-white/10 space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="text-[10px] uppercase tracking-widest text-white/70 flex items-center gap-1.5">
                      <Users className="w-3.5 h-3.5 text-blue-400" /> Registered Student Participants *
                      <span className="text-blue-400 font-bold ml-1">
                        ({editSelectedStudentIds.length} selected)
                      </span>
                    </label>
                    <div className="flex gap-2 text-[10px]">
                      <button
                        type="button"
                        onClick={() => setEditSelectedStudentIds(students.map((s) => s.id))}
                        className="text-blue-400 hover:underline"
                      >
                        Select All
                      </button>
                      <span className="text-white/20">|</span>
                      <button
                        type="button"
                        onClick={() => setEditSelectedStudentIds([])}
                        className="text-white/40 hover:underline"
                      >
                        Clear
                      </button>
                    </div>
                  </div>

                  <div className="relative">
                    <Search className="w-4 h-4 absolute left-3 top-2.5 text-white/30" />
                    <input
                      value={editStudentSearch}
                      onChange={(e) => setEditStudentSearch(e.target.value)}
                      placeholder="Filter student roster by name, number, program..."
                      className={`${inputStyle} pl-9`}
                    />
                  </div>

                  {loadingEditDetails ? (
                    <div className="p-4 text-center text-xs text-white/40 flex items-center justify-center gap-2">
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Loading enrolled participants...
                    </div>
                  ) : (
                    <div className="max-h-48 overflow-y-auto border border-white/10 divide-y divide-white/5 bg-black/40">
                      {editFilteredStudents.map((st) => {
                        const isSelected = editSelectedStudentIds.includes(st.id);
                        return (
                          <div
                            key={st.id}
                            onClick={() => toggleEditStudent(st.id)}
                            className={`p-2 flex items-center justify-between cursor-pointer transition-colors text-xs font-mono ${
                              isSelected ? "bg-blue-600/20 text-white" : "hover:bg-white/5 text-white/70"
                            }`}
                          >
                            <div className="flex items-center gap-2.5">
                              <input
                                type="checkbox"
                                checked={isSelected}
                                onChange={() => {}}
                                className="rounded border-white/30"
                              />
                              <div>
                                <div className="font-bold text-[11px]">{st.full_name}</div>
                                <div className="text-[9px] text-white/40">
                                  {st.student_number} · {st.department} · {st.program}
                                </div>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                {editDate && editStartTime && editEndTime && (
                  <div className="p-2.5 bg-white/5 border border-white/10 text-[11px] text-white/70">
                    <span className="text-white/40">Updated Window:</span>{" "}
                    <strong className="text-emerald-400">
                      {editDate} {editStartTime} → {editOvernight && editEndDate ? editEndDate : editDate} {editEndTime} ({editTimezone})
                    </strong>
                  </div>
                )}
              </div>

              <div className="pt-3 border-t border-white/10 flex justify-end gap-3 sticky bottom-0 bg-black/90 backdrop-blur-md pb-2 -mb-2">
                <button
                  type="button"
                  onClick={() => setEditScheduleSession(null)}
                  className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingSchedule || loadingEditDetails}
                  className="px-5 py-2 bg-emerald-600/30 border border-emerald-500 text-white text-xs uppercase tracking-widest font-bold hover:bg-emerald-600/50 flex items-center gap-1.5 disabled:opacity-30"
                >
                  {savingSchedule && <RefreshCw className="w-3.5 h-3.5 animate-spin" />}
                  Save Session Changes
                </button>
              </div>
            </form>
          </div>,
          document.body
        )}

      {/* ======================================================================
          CREATE EXAM MODAL
      ====================================================================== */}
      {showExamModal &&
        createPortal(
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Create New Examination"
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-black/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setShowExamModal(false);
            }}
          >
            <form
              onSubmit={handleCreateExam}
              className="glass-panel w-full max-w-md p-6 border-white/20 space-y-4 shadow-2xl relative"
            >
              <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <h3 className="text-sm font-bold tracking-widest uppercase text-white flex items-center gap-2">
                <GraduationCap className="w-4 h-4 text-blue-400" /> Create New Examination
              </h3>
              <button
                type="button"
                onClick={() => setShowExamModal(false)}
                className="text-white/40 hover:text-white"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div>
              <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                Course *
              </label>
              <select
                required
                value={newExamCourseId}
                onChange={(e) => setNewExamCourseId(e.target.value)}
                className={inputStyle}
              >
                <option value="">-- Choose course --</option>
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} - {c.name} ({c.department})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                Examination Title *
              </label>
              <input
                required
                value={newExamTitle}
                onChange={(e) => setNewExamTitle(e.target.value)}
                placeholder="e.g. Midterm Examination Fall 2026"
                className={inputStyle}
              />
            </div>

            <div>
              <label className="block text-[10px] uppercase font-mono tracking-widest text-white/70 mb-1">
                Duration (Minutes) *
              </label>
              <input
                type="number"
                required
                min={15}
                max={480}
                value={newExamDuration}
                onChange={(e) => setNewExamDuration(e.target.value)}
                className={inputStyle}
              />
            </div>

            <div className="pt-2 border-t border-white/10 flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowExamModal(false)}
                className="px-4 py-2 border border-white/20 text-xs uppercase tracking-widest text-white/60 hover:text-white"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={creatingExam}
                className="px-5 py-2 bg-blue-600/30 border border-blue-500 text-white text-xs uppercase tracking-widest font-bold hover:bg-blue-600/50 disabled:opacity-30"
              >
                {creatingExam ? "Creating..." : "Create Examination"}
              </button>
            </div>
          </form>
        </div>,
        document.body
      )}
    </div>
  );
}
