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
  getSessionAttendance,
  manualReviewAttendance,
} from "../../services/groupSessionService";
import { apiErrorMessage } from "../../services/httpClient";

const inputStyle = "np-input";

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

export default function AdminSessions() {
  const [searchParams] = useSearchParams();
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
    <div className="space-y-6 flex flex-col min-h-[calc(100vh-120px)] w-full">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 shrink-0">
        <div>
          <h1 className="np-page-title flex items-center gap-3">
            <CalendarClock className="w-7 h-7 text-[#60A5FA]" /> Group Examination &amp; Session Control
          </h1>
          <p className="text-sm text-[#B8C4D6] mt-1">
            Schedule group sessions, assign invigilators, manage acceptance &amp; reassignments
          </p>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <button
            onClick={() => {
              resetWizard();
              setShowCreateModal(true);
            }}
            className="np-btn np-btn-primary font-semibold"
          >
            <Plus className="w-4 h-4" /> Create &amp; Schedule Examination
          </button>
          <button
            onClick={fetchAllData}
            disabled={loading}
            className="np-btn np-btn-secondary"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-3.5 rounded-xl bg-[#F87171]/15 border border-[#F87171]/45 text-[#F87171] text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError("")} className="hover:text-[#F1F5F9]"><X className="w-4 h-4" /></button>
        </div>
      )}
      {successMsg && (
        <div data-testid="success-banner" className="p-3.5 rounded-xl bg-[#34D399]/15 border border-[#34D399]/45 text-[#34D399] text-sm flex items-center justify-between">
          <span>{successMsg}</span>
          <button onClick={() => setSuccessMsg("")} className="hover:text-[#F1F5F9]"><X className="w-4 h-4" /></button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex overflow-x-auto border-b border-[#303D52] text-sm">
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
            className={`px-4 py-3 border-b-2 font-semibold transition-colors whitespace-nowrap shrink-0 ${
              filterTab === tab.key
                ? "border-[#60A5FA] text-[#60A5FA] bg-[#202C42]"
                : "border-transparent text-[#94A3B8] hover:text-[#F1F5F9]"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Session Cards List */}
      <div className="flex-1 overflow-y-auto">
        {loading && (
          <div className="p-12 text-center text-[#94A3B8] text-sm animate-pulse">
            Loading group sessions...
          </div>
        )}

        {!loading && filteredSessions.length === 0 && (
          <div className="p-12 text-center border border-[#303D52] border-dashed rounded-xl text-[#94A3B8] text-sm">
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
                className={`np-card relative overflow-hidden flex flex-col justify-between ${
                  s.id === highlightedSessionId
                    ? "border-[#34D399] ring-2 ring-[#34D399]/35"
                    : isDeclined
                    ? "border-[#F87171]/55"
                    : isExpired
                    ? "border-[#FBBF24]/55"
                    : isPending
                    ? "border-[#FBBF24]/45"
                    : "border-[#303D52]"
                }`}
              >
                <div>
                  {/* Card Header */}
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="np-badge np-badge-neutral font-mono">
                          {s.session_code}
                        </span>
                        {s.id === highlightedSessionId && (
                          <span className="np-badge np-badge-success">
                            Newly Scheduled
                          </span>
                        )}
                      </div>
                      <h3 className="np-card-title mt-2.5">
                        {s.title}
                      </h3>
                      <div className="text-[13px] text-[#60A5FA] font-medium mt-0.5">
                        {s.course_code} · {s.exam_title}
                      </div>
                    </div>
                    {/* Status Badges */}
                    <div className="flex flex-col items-end gap-1.5 shrink-0">
                      <span
                        className={`np-badge ${
                          isCancelled
                            ? "np-badge-neutral"
                            : isCompleted
                            ? "np-badge-success"
                            : isLive
                            ? "np-badge-success"
                            : "np-badge-info"
                        }`}
                      >
                        {isCompleted && s.actual_end
                          ? `COMPLETED (${new Date(s.actual_end).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })})`
                          : s.status}
                      </span>

                      <span
                        className={`np-badge ${
                          isAccepted
                            ? "np-badge-success"
                            : isDeclined
                            ? "np-badge-danger"
                            : isExpired || isPending
                            ? "np-badge-warning"
                            : "np-badge-neutral"
                        }`}
                      >
                        {isAccepted && <Check className="w-3.5 h-3.5" />}
                        {isDeclined && <XCircle className="w-3.5 h-3.5" />}
                        {(isExpired || isPending) && <Clock className="w-3.5 h-3.5" />}
                        DUTY: {s.assignment_status}
                      </span>
                    </div>
                  </div>

                  {/* Declined Notice Alert */}
                  {isDeclined && (
                    <div className="my-3 p-3 rounded-lg bg-[#F87171]/15 border border-[#F87171]/45 text-[#F1F5F9] text-[13px]">
                      <div className="font-semibold flex items-center gap-1.5 text-[#F87171]">
                        <ShieldAlert className="w-4 h-4" /> Invigilator Declined Assignment
                      </div>
                      <div className="mt-1 text-[#B8C4D6]">
                        Reason: {s.decline_reason || "No decline reason specified."}
                      </div>
                      <div className="mt-1 text-xs text-[#F87171] font-medium">
                        Action required: Reassign to an active invigilator below.
                      </div>
                    </div>
                  )}

                  {/* Expired Duty Alert */}
                  {isExpired && (
                    <div className="my-3 p-3 rounded-lg bg-[#FBBF24]/15 border border-[#FBBF24]/45 text-[#F1F5F9] text-[13px]">
                      <div className="font-semibold flex items-center gap-1.5 text-[#FBBF24]">
                        <Clock className="w-4 h-4" /> Acceptance Deadline Expired
                      </div>
                      <div className="mt-1 text-[#B8C4D6]">
                        Invigilator did not accept duty within the 24-hour window.
                      </div>
                      <div className="mt-1 text-xs text-[#FBBF24] font-medium">
                        Action required: Reassign duty to an available invigilator.
                      </div>
                    </div>
                  )}

                  {/* Session Details with Explicit Date & Times */}
                  <div className="space-y-2 my-3.5 text-[13px] text-[#B8C4D6] border-t border-b border-[#303D52] py-3">
                    <div className="flex justify-between gap-2">
                      <span className="text-[#94A3B8]">Date:</span>
                      <span className="text-[#F1F5F9] font-medium">{s.scheduled_start ? new Date(s.scheduled_start).toLocaleDateString() : "TBD"}</span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-[#94A3B8]">Start - End Time:</span>
                      <span className="text-[#34D399] font-semibold">
                        {s.scheduled_start ? new Date(s.scheduled_start).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "TBD"} — {s.scheduled_end ? new Date(s.scheduled_end).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : "TBD"}
                      </span>
                    </div>
                    {isPending && s.acceptance_deadline && (
                      <div className="flex justify-between gap-2 text-[#FBBF24]">
                        <span>Accept Before:</span>
                        <span className="font-semibold">
                          {new Date(s.acceptance_deadline).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}
                        </span>
                      </div>
                    )}
                    <div className="flex justify-between gap-2">
                      <span className="text-[#94A3B8]">Duration:</span>
                      <span className="text-[#F1F5F9]">{s.duration_minutes} mins</span>
                    </div>
                    {s.room_location && (
                      <div className="flex justify-between gap-2">
                        <span className="text-[#94A3B8]">Location:</span>
                        <span className="text-[#F1F5F9]">{s.room_location}</span>
                      </div>
                    )}
                    <div className="flex justify-between gap-2">
                      <span className="text-[#94A3B8]">Primary Invigilator:</span>
                      <span className="text-[#60A5FA] font-semibold">{s.primary_invigilator_name}</span>
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-[#94A3B8]">Enrolled Students:</span>
                      <span className="text-[#F1F5F9] font-semibold flex items-center gap-1.5">
                        <Users className="w-3.5 h-3.5 text-[#94A3B8]" /> {s.participant_count}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Card Actions */}
                <div className="pt-3 flex flex-wrap items-center gap-2 border-t border-[#303D52]">
                  <button
                    onClick={() => setViewSession(s)}
                    className="flex-1 np-btn np-btn-sm np-btn-secondary"
                  >
                    <Eye className="w-4 h-4" /> Details
                  </button>

                  <button
                    onClick={() => handleOpenAttendance(s)}
                    className="np-btn np-btn-sm bg-[#34D399]/15 hover:bg-[#34D399]/25 text-[#34D399] border border-[#34D399]/40 font-semibold"
                    title="View Automatic Biometric Attendance"
                  >
                    <CheckCircle2 className="w-4 h-4" /> Attendance
                  </button>

                  {s.status === "COMPLETED" && (
                    <>
                      <Link
                        to={`/app/reports?session=${s.session_code}`}
                        className="np-btn np-btn-sm bg-[#60A5FA]/15 hover:bg-[#60A5FA]/25 border border-[#60A5FA]/40 text-[#60A5FA] font-semibold"
                      >
                        <FileText className="w-4 h-4" /> Report
                      </Link>
                      <Link
                        to={`/app/alerts?session=${s.session_code}`}
                        className="np-btn np-btn-sm np-btn-secondary"
                      >
                        <AlertTriangle className="w-4 h-4" /> Alerts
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
                      className={`np-btn np-btn-sm font-semibold ${
                        isDeclined
                          ? "bg-[#DC2626] hover:bg-[#B91C1C] text-[#F1F5F9]"
                          : isExpired
                          ? "bg-[#D97706] hover:bg-[#B45309] text-[#F1F5F9]"
                          : "np-btn-primary"
                      }`}
                    >
                      <UserCog className="w-4 h-4" /> Reassign
                    </button>
                  )}

                  {/* Edit and Cancel ONLY for SCHEDULED sessions */}
                  {isScheduled && (
                    <>
                      <button
                        onClick={() => openEditScheduleModal(s)}
                        className="np-btn np-btn-sm bg-[#34D399]/15 hover:bg-[#34D399]/25 border border-[#34D399]/40 text-[#34D399] font-semibold"
                        title="Edit examination schedule"
                      >
                        <CalendarClock className="w-4 h-4" /> Edit
                      </button>
                      <button
                        onClick={() => {
                          setCancelTarget(s);
                          setCancelReason("");
                        }}
                        className="p-2 text-[#94A3B8] hover:text-[#F87171] border border-[#303D52] rounded-lg hover:border-[#F87171]/50 hover:bg-[#F87171]/10"
                        title="Cancel session"
                      >
                        <X className="w-4 h-4" />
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setShowCreateModal(false);
            }}
          >
            <div className="np-modal w-full max-w-2xl max-h-[85vh] flex flex-col relative">
              <div className="flex items-center justify-between pb-3.5 border-b border-[#303D52] shrink-0">
              <div>
                <h3 className="np-section-title flex items-center gap-2">
                  <CalendarClock className="w-5 h-5 text-[#60A5FA]" /> Schedule Group Examination Session
                </h3>
                <p className="text-[13px] text-[#B8C4D6] mt-0.5">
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
              <button onClick={() => setShowCreateModal(false)} className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]">
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Wizard Body */}
            <div className="flex-1 overflow-y-auto py-4 space-y-4">
              {/* STEP 1: Course & Title */}
              {wizardStep === 1 && (
                <div className="space-y-4">
                  <div>
                    <label className="np-label">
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
                    <label className="np-label">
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
                    <div className="pt-2 border-t border-[#303D52]">
                      <label className="np-label text-[#B8C4D6]">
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
                        className={inputStyle}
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
                  <div className="flex border border-[#303D52] bg-[#101625] p-1 rounded-lg gap-1 text-sm">
                    <button
                      type="button"
                      onClick={() => {
                        setSelectionMode("BATCH");
                        if (universityRoster?.students) {
                          setSelectedStudentIds(universityRoster.students.map((st) => st.id));
                        }
                      }}
                      className={`flex-1 py-2 px-3 rounded-md text-center transition-colors font-semibold ${
                        selectionMode === "BATCH"
                          ? "bg-[#2563EB] text-[#F1F5F9] shadow-sm"
                          : "text-[#B8C4D6] hover:text-[#F1F5F9] hover:bg-[#202C42]"
                      }`}
                    >
                      University Batch Roster (SP23 / BCS / C)
                    </button>
                    <button
                      type="button"
                      onClick={() => setSelectionMode("INDIVIDUAL")}
                      className={`flex-1 py-2 px-3 rounded-md text-center transition-colors font-semibold ${
                        selectionMode === "INDIVIDUAL"
                          ? "bg-[#2563EB] text-[#F1F5F9] shadow-sm"
                          : "text-[#B8C4D6] hover:text-[#F1F5F9] hover:bg-[#202C42]"
                      }`}
                    >
                      Individual Directory Search
                    </button>
                  </div>

                  {selectionMode === "BATCH" ? (
                    <div className="space-y-3.5">
                      {/* Academic Hierarchy Dropdowns */}
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <div>
                          <label className="np-label">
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
                          <label className="np-label">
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
                          <label className="np-label">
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
                      <div className="p-3.5 bg-[#101625] border border-[#303D52] rounded-lg text-[13px] flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="text-[#B8C4D6]">Total Students: </span>
                          <strong className="text-[#F1F5F9] font-semibold">{universityRoster?.total_students ?? 3}</strong>
                        </div>
                        <div>
                          <span className="text-[#B8C4D6]">Facial Profiles Enrolled: </span>
                          <strong className="text-[#34D399] font-semibold">{universityRoster?.face_enrolled_count ?? 3}</strong>
                        </div>
                        <div>
                          <span className="text-[#B8C4D6]">Enrollment Pending/Failed: </span>
                          <strong className="text-[#FBBF24] font-semibold">{universityRoster?.pending_count ?? 0}</strong>
                        </div>
                      </div>

                      {/* Roster Candidate List */}
                      <div className="border border-[#303D52] rounded-lg bg-[#101625] divide-y divide-[#303D52] max-h-56 overflow-y-auto">
                        {rosterLoading ? (
                          <div className="p-4 text-center text-[#94A3B8] text-sm">Loading authorized section roster...</div>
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
                                className={`p-3 flex items-center justify-between cursor-pointer transition-colors text-sm ${
                                  isSelected ? "bg-[#202C42] text-[#F1F5F9]" : "hover:bg-[#202C42]/50 text-[#B8C4D6]"
                                }`}
                              >
                                <div className="flex items-center gap-3">
                                  <input
                                    type="checkbox"
                                    checked={isSelected}
                                    onChange={() => {}}
                                    className="rounded border-[#303D52]"
                                  />
                                  <div>
                                    <div className="font-semibold text-[#F1F5F9] flex flex-wrap items-center gap-2">
                                      <span>{st.full_name}</span>
                                      <span className="text-[#60A5FA] font-mono text-[13px]">
                                        ({st.roll_number})
                                      </span>
                                    </div>
                                    <div className="text-[13px] text-[#94A3B8]">
                                      Batch {selectedBatchCode} · {selectedProgramCode} · Section {selectedSectionCode}
                                    </div>
                                  </div>
                                </div>
                                <div className="flex items-center gap-2">
                                  <span className="np-badge np-badge-success">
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
                    <div className="space-y-3">
                      <div className="flex items-center justify-between text-sm">
                        <span className="text-[#B8C4D6]">
                          Selected:{" "}
                          <strong className="text-[#60A5FA] font-semibold">{selectedStudentIds.length}</strong> students
                        </span>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={selectAllFiltered}
                            className="np-btn np-btn-sm np-btn-secondary"
                          >
                            Select All
                          </button>
                          <button
                            type="button"
                            onClick={clearSelection}
                            className="np-btn np-btn-sm np-btn-secondary"
                          >
                            Clear
                          </button>
                        </div>
                      </div>

                      <div className="relative">
                        <Search className="w-4 h-4 absolute left-3.5 top-3.5 text-[#94A3B8]" />
                        <input
                          value={studentSearch}
                          onChange={(e) => setStudentSearch(e.target.value)}
                          placeholder="Filter students by name, ID number, or program..."
                          className={`${inputStyle} pl-10`}
                        />
                      </div>

                      <div className="max-h-64 overflow-y-auto border border-[#303D52] rounded-lg bg-[#101625] divide-y divide-[#303D52]">
                        {filteredStudents.map((st) => {
                          const isSelected = selectedStudentIds.includes(st.id);
                          return (
                            <div
                              key={st.id}
                              onClick={() => toggleStudent(st.id)}
                              className={`p-3 flex items-center justify-between cursor-pointer transition-colors text-sm ${
                                isSelected ? "bg-[#202C42] text-[#F1F5F9]" : "hover:bg-[#202C42]/50 text-[#B8C4D6]"
                              }`}
                            >
                              <div className="flex items-center gap-3">
                                <input
                                  type="checkbox"
                                  checked={isSelected}
                                  onChange={() => {}} // handled by parent onClick
                                  className="rounded border-[#303D52]"
                                />
                                <div>
                                  <div className="font-semibold text-[#F1F5F9]">{st.full_name}</div>
                                  <div className="text-[13px] text-[#94A3B8]">
                                    <span className="font-mono">{st.student_number}</span> · {st.department} · {st.program}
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

              {/* STEP 3: Timing, Scheduling & Location */}
              {wizardStep === 3 && (
                <div className="space-y-4">
                  <div className="p-3.5 rounded-lg bg-[#60A5FA]/15 border border-[#60A5FA]/40 text-sm text-[#F1F5F9] flex flex-wrap items-center justify-between gap-2">
                    <span>Configure exact examination date, window and location:</span>
                    {scheduledStart && scheduledEnd && !isNaN(new Date(scheduledStart).getTime()) && !isNaN(new Date(scheduledEnd).getTime()) && (
                      <span className="font-semibold text-[#34D399]">
                        Duration: {Math.max(0, Math.round((new Date(scheduledEnd).getTime() - new Date(scheduledStart).getTime()) / 60000))} mins
                      </span>
                    )}
                  </div>

                  {/* Date, Start Time, End Time Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                    <div>
                      <label className="np-label">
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
                      <label className="np-label">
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
                      <label className="np-label">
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
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 items-center">
                    <div>
                      <label className="np-label">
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
                      <label className="flex items-center gap-2.5 cursor-pointer text-sm text-[#F1F5F9]">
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
                          className="rounded border-[#303D52]"
                        />
                        <span>Overnight session (spans past midnight)</span>
                      </label>
                      {isOvernight && (
                        <div className="mt-2.5">
                          <label className="np-label">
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
                    <label className="np-label">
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
                    <div className="p-3.5 rounded-lg bg-[#F87171]/15 border border-[#F87171]/50 text-sm text-[#F87171] font-medium">
                      ⚠ Invalid Schedule: Scheduled end time must be later than scheduled start time.
                    </div>
                  )}

                  {/* Conflict Check Output */}
                  {checkingConflicts && (
                    <div className="p-2 text-sm text-[#60A5FA] animate-pulse">
                      Checking scheduling availability...
                    </div>
                  )}

                  {conflicts && conflicts.has_conflicts && (
                    <div className="p-3.5 rounded-lg bg-[#F87171]/15 border border-[#F87171]/50 text-sm text-[#F1F5F9] space-y-1.5">
                      <div className="font-semibold flex items-center gap-2 text-[#F87171]">
                        <ShieldAlert className="w-4 h-4" /> Scheduling Conflicts Detected:
                      </div>
                      {conflicts.student_conflicts.map((c, i) => (
                        <div key={i} className="text-[13px] text-[#B8C4D6]">
                          • Student <strong className="text-[#F1F5F9]">{c.student_name}</strong> (<span className="font-mono">{c.student_number}</span>) is in overlapping session{" "}
                          <strong className="font-mono text-[#F1F5F9]">{c.conflicting_session_code}</strong> ({fmt(c.conflict_start)} - {fmt(c.conflict_end)})
                        </div>
                      ))}
                      {conflicts.invigilator_conflict && (
                        <div className="text-[13px] text-[#FBBF24]">
                          • Invigilator <strong>{conflicts.invigilator_conflict.invigilator_name}</strong> is already
                          assigned to session <strong className="font-mono">{conflicts.invigilator_conflict.conflicting_session_code}</strong>.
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
                    <label className="np-label">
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
                  <div className="p-4 rounded-xl bg-[#101625] border border-[#303D52] space-y-2.5 text-sm">
                    <div className="text-[13px] font-semibold text-[#B8C4D6] pb-2 border-b border-[#303D52]">
                      Confirmation Summary of Examination &amp; Schedule
                    </div>
                    <div>
                      <span className="text-[#94A3B8]">Subject / Course:</span>{" "}
                      <strong className="text-[#F1F5F9]">
                        {courses.find((c) => c.id === selectedCourseId)?.code ||
                          exams.find((x) => x.id === selectedExamId)?.course_code ||
                          "N/A"}{" "}
                        ({courses.find((c) => c.id === selectedCourseId)?.name ||
                          exams.find((x) => x.id === selectedExamId)?.title ||
                          "N/A"})
                      </strong>
                    </div>
                    <div>
                      <span className="text-[#94A3B8]">Examination Title:</span>{" "}
                      <strong className="text-[#F1F5F9]">{sessionTitle}</strong>
                    </div>
                    <div>
                      <span className="text-[#94A3B8]">Scheduled Window:</span>{" "}
                      <strong className="text-[#34D399]">
                        {fmt(scheduledStart)} to {fmt(scheduledEnd)} ({timeZone})
                      </strong>
                    </div>
                    <div>
                      <span className="text-[#94A3B8]">Student Participants:</span>{" "}
                      <strong className="text-[#60A5FA]">{selectedStudentIds.length}</strong> students enrolled
                      {selectionMode === "BATCH" && universityRoster?.students && (
                        <div className="mt-2 pl-3 border-l-2 border-[#60A5FA]/50 text-[13px] text-[#B8C4D6] space-y-1">
                          <div className="text-xs font-semibold text-[#94A3B8] mb-1">
                            Snapshot: Batch {selectedBatchCode} · {selectedProgramCode} · Section {selectedSectionCode}
                          </div>
                          {universityRoster.students.map((st) => (
                            <div key={st.id} className="text-[13px] text-[#34D399] flex items-center justify-between gap-2">
                              <span>• {st.full_name} (<span className="font-mono">{st.roll_number}</span>)</span>
                              <span className="np-badge np-badge-success">Biometrics Enrolled</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    <div>
                      <span className="text-[#94A3B8]">Assigned Invigilator:</span>{" "}
                      <strong className="text-[#34D399]">
                        {invigilators.find((i) => i.id === selectedInvigilatorId)?.full_name || "None selected"}
                      </strong>
                    </div>
                    {roomLocation && (
                      <div>
                        <span className="text-[#94A3B8]">Room / Location:</span>{" "}
                        <strong className="text-[#F1F5F9]">{roomLocation}</strong>
                      </div>
                    )}
                    <div className="pt-2 text-[13px] text-[#FBBF24]">
                      Note: Initial assignment status will be <strong>PENDING</strong>. The invigilator must accept the
                      assignment before they are granted session monitoring access.
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Wizard Navigation Footer */}
            <div className="pt-3.5 border-t border-[#303D52] flex items-center justify-between shrink-0">
              <button
                type="button"
                disabled={wizardStep === 1}
                onClick={() => setWizardStep((prev) => prev - 1)}
                className="np-btn np-btn-secondary"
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
                  className="np-btn np-btn-primary font-semibold"
                >
                  Next Step
                </button>
              ) : (
                <button
                  type="button"
                  disabled={creating || !selectedInvigilatorId}
                  onClick={handleCreateGroupSession}
                  className="np-btn bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
                >
                  {creating ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
                  Schedule &amp; Assign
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setReassignSession(null);
            }}
          >
            <div className="np-modal w-full max-w-lg space-y-4 relative">
              <div className="flex items-center justify-between pb-3 border-b border-[#303D52]">
              <h3 className="np-section-title flex items-center gap-2">
                <UserCog className="w-5 h-5 text-[#60A5FA]" /> Reassign Examination Invigilator
              </h3>
              <button onClick={() => setReassignSession(null)} className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="text-sm space-y-1.5 p-3.5 bg-[#101625] border border-[#303D52] rounded-lg">
              <div>
                <span className="text-[#94A3B8]">Session:</span> <span className="font-mono text-[#F1F5F9]">{reassignSession.session_code}</span> -{" "}
                <span className="text-[#F1F5F9]">{reassignSession.title}</span>
              </div>
              <div>
                <span className="text-[#94A3B8]">Current Invigilator:</span>{" "}
                <span className="text-[#F87171] font-semibold">{reassignSession.primary_invigilator_name}</span> (
                {reassignSession.assignment_status})
              </div>
              {reassignSession.decline_reason && (
                <div className="text-[#F87171]">
                  <span className="text-[#94A3B8]">Decline Reason:</span> {reassignSession.decline_reason}
                </div>
              )}
              <div>
                <span className="text-[#94A3B8]">Scheduled Time:</span> <span className="text-[#B8C4D6]">{fmt(reassignSession.scheduled_start)} -{" "}
                {fmt(reassignSession.scheduled_end)}</span>
              </div>
            </div>

            <div>
              <label className="np-label">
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
              <label className="np-label">
                Reassignment Reason / Administrative Note
              </label>
              <textarea
                value={reassignReason}
                onChange={(e) => setReassignReason(e.target.value)}
                placeholder="Optional reason for audit trail..."
                rows={2}
                className="np-textarea"
              />
            </div>

            <div className="pt-3 border-t border-[#303D52] flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setReassignSession(null)}
                className="np-btn np-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={reassigning || !reassignInvigilatorId}
                onClick={handleReassign}
                className="np-btn np-btn-primary font-semibold"
              >
                {reassigning ? <RefreshCw className="w-4 h-4 animate-spin" /> : <UserCheck className="w-4 h-4" />}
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setCancelTarget(null);
            }}
          >
            <div className="np-modal w-full max-w-md space-y-4 relative">
              <h3 className="np-section-title flex items-center gap-2">
                <XCircle className="w-5 h-5 text-[#F87171]" /> Cancel Examination Session
              </h3>
              <p className="text-sm text-[#B8C4D6]">
                Are you sure you want to cancel session <strong className="font-mono text-[#F1F5F9]">{cancelTarget.session_code}</strong>?
              </p>
              <div>
                <label className="np-label">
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
                  className="np-btn np-btn-secondary"
                >
                  Dismiss
                </button>
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={handleCancelSession}
                  className="np-btn bg-[#DC2626] hover:bg-[#B91C1C] text-[#F1F5F9] font-semibold"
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setViewSession(null);
            }}
          >
            <div className="np-modal w-full max-w-2xl max-h-[85vh] flex flex-col relative">
              <div className="flex items-center justify-between pb-3.5 border-b border-[#303D52] shrink-0">
                <div>
                  <h3 className="np-section-title flex items-center gap-2">
                    <FileText className="w-5 h-5 text-[#60A5FA]" /> Session Details: <span className="font-mono">{viewSession.session_code}</span>
                  </h3>
                  <p className="text-[13px] text-[#94A3B8] mt-0.5">
                    {viewSession.course_code} · {viewSession.exam_title}
                  </p>
                </div>
                <button onClick={() => setViewSession(null)} className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]">
                  <X className="w-5 h-5" />
                </button>
              </div>

            <div className="flex-1 overflow-y-auto py-4 space-y-5">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 rounded-xl bg-[#101625] border border-[#303D52] text-[13px]">
                <div>
                  <span className="text-[#94A3B8]">Title:</span> <span className="text-[#F1F5F9] font-medium">{viewSession.title}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Status:</span> <span className="text-[#F1F5F9] font-medium">{viewSession.status}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Scheduled Start:</span> <span className="text-[#F1F5F9]">{fmt(viewSession.scheduled_start)}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Scheduled End:</span> <span className="text-[#F1F5F9]">{fmt(viewSession.scheduled_end)}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Time Zone:</span>{" "}
                  <strong className="text-[#34D399]">{viewSession.timezone || "UTC"}</strong>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Room / Location:</span>{" "}
                  <span className="text-[#F1F5F9]">{viewSession.room_location || "Not specified"}</span>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Assigned Invigilator:</span>{" "}
                  <strong className="text-[#60A5FA]">{viewSession.primary_invigilator_name}</strong>
                </div>
                <div>
                  <span className="text-[#94A3B8]">Assignment Status:</span>{" "}
                  <span
                    className={`font-semibold ${
                      viewSession.assignment_status === "ACCEPTED"
                        ? "text-[#34D399]"
                        : viewSession.assignment_status === "DECLINED"
                        ? "text-[#F87171]"
                        : "text-[#FBBF24]"
                    }`}
                  >
                    {viewSession.assignment_status}
                  </span>
                </div>
                {viewSession.decline_reason && (
                  <div className="sm:col-span-2 text-[#F87171]">
                    <span className="text-[#94A3B8]">Decline Reason:</span> {viewSession.decline_reason}
                  </div>
                )}
              </div>

              {/* Participants Roster */}
              <div>
                <h4 className="np-card-title mb-2.5 flex items-center gap-2">
                  <Users className="w-4 h-4 text-[#60A5FA]" /> Enrolled Student Participants (
                  {viewSession.participants?.length || viewSession.participant_count})
                </h4>
                <div className="max-h-56 overflow-y-auto border border-[#303D52] rounded-lg bg-[#101625] divide-y divide-[#303D52]">
                  {(viewSession.participants || []).map((p) => (
                    <div key={p.id} className="p-3 flex items-center justify-between text-sm">
                      <div>
                        <div className="font-semibold text-[#F1F5F9]">{p.student_name}</div>
                        <div className="text-[13px] font-mono text-[#94A3B8]">{p.student_number}</div>
                      </div>
                      <span className="np-badge np-badge-neutral">
                        {p.attendance_status}
                      </span>
                    </div>
                  ))}
                  {(!viewSession.participants || viewSession.participants.length === 0) && (
                    <div className="p-4 text-center text-[#94A3B8] text-sm">
                      {viewSession.participant_count} student records enrolled in this session.
                    </div>
                  )}
                </div>
              </div>

              {/* Assignment Audit History */}
              {viewSession.history && viewSession.history.length > 0 && (
                <div>
                  <h4 className="np-card-title mb-2.5">
                    Assignment History Audit Trail
                  </h4>
                  <div className="space-y-2 text-[13px]">
                    {viewSession.history.map((h) => (
                      <div key={h.id} className="p-3 rounded-lg bg-[#101625] border border-[#303D52] flex items-center justify-between gap-2">
                        <div>
                          <span className="font-semibold text-[#F1F5F9]">{h.invigilator_name}</span>{" "}
                          <span className="text-[#94A3B8]">({h.status})</span>
                          {h.decline_reason && (
                            <span className="text-[#F87171] ml-2">Reason: {h.decline_reason}</span>
                          )}
                        </div>
                        <span className="text-xs text-[#94A3B8]">{fmt(h.created_at)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="pt-3.5 border-t border-[#303D52] flex flex-wrap justify-end gap-3">
              {viewSession.status === "SCHEDULED" && (
                <button
                  onClick={() => {
                    const target = viewSession;
                    setViewSession(null);
                    openEditScheduleModal(target);
                  }}
                  className="np-btn bg-[#34D399]/15 border border-[#34D399]/40 text-[#34D399] hover:bg-[#34D399]/25 font-semibold"
                >
                  <CalendarClock className="w-4 h-4" /> Edit Schedule
                </button>
              )}
              <button
                onClick={() => {
                  const target = viewSession;
                  setViewSession(null);
                  handleOpenAttendance(target);
                }}
                className="np-btn bg-[#34D399]/15 border border-[#34D399]/40 text-[#34D399] hover:bg-[#34D399]/25 font-semibold"
              >
                <CheckCircle2 className="w-4 h-4" /> View Attendance
              </button>
              <button
                onClick={() => setViewSession(null)}
                className="np-btn np-btn-secondary"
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
            className="fixed inset-0 z-50 bg-[#0D101B]/80 backdrop-blur-sm flex items-center justify-center p-4 overflow-y-auto"
          >
            <div
              className="np-modal max-w-5xl w-full my-8 space-y-5 text-[#F1F5F9] relative"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Header */}
              <div className="flex items-start justify-between border-b border-[#303D52] pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <CheckCircle2 className="w-5 h-5 text-[#34D399]" />
                    <h3 className="np-section-title">
                      Exam Session Attendance
                    </h3>
                    <span className="np-badge np-badge-success">
                      {attendanceSummary?.session_status || attendanceSession.status}
                    </span>
                  </div>
                  <p className="text-sm text-[#B8C4D6] mt-1">
                    {attendanceSession.exam_title || attendanceSession.title} · Session Code:{" "}
                    <strong className="font-mono text-[#60A5FA]">{attendanceSession.session_code}</strong>
                  </p>
                  <div className="flex flex-wrap items-center gap-3 text-[13px] text-[#94A3B8] mt-1.5">
                    <span>Batch: <strong className="text-[#F1F5F9]">SP23</strong></span>
                    <span>Program: <strong className="text-[#F1F5F9]">BCS</strong></span>
                    <span>Section: <strong className="text-[#F1F5F9]">C</strong></span>
                    <span>Invigilator: <strong className="text-[#60A5FA]">{attendanceSession.primary_invigilator_name}</strong></span>
                    <span>Date: <strong className="text-[#F1F5F9]">{fmt(attendanceSession.scheduled_start)}</strong></span>
                  </div>
                </div>
                <button
                  onClick={() => setAttendanceSession(null)}
                  className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]"
                  title="Close Attendance View"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              {attendanceLoading ? (
                <div className="py-16 text-center text-[#94A3B8] text-sm space-y-2">
                  <RefreshCw className="w-6 h-6 animate-spin mx-auto text-[#34D399]" />
                  <p>Loading session attendance records...</p>
                </div>
              ) : attendanceSummary ? (
                <>
                  {/* Summary KPI Cards */}
                  <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
                    <div className="p-3 rounded-lg bg-[#101625] border border-[#303D52] text-center">
                      <div className="text-xs font-medium text-[#94A3B8]">Registered</div>
                      <div className="text-2xl font-bold text-[#F1F5F9] mt-1 tabular-nums">{attendanceSummary.total_registered}</div>
                    </div>
                    <div className="p-3 rounded-lg bg-[#34D399]/10 border border-[#34D399]/35 text-center">
                      <div className="text-xs font-medium text-[#34D399]">Present</div>
                      <div className="text-2xl font-bold text-[#34D399] mt-1 tabular-nums">{attendanceSummary.present_count}</div>
                    </div>
                    <div className="p-3 rounded-lg bg-[#F87171]/10 border border-[#F87171]/35 text-center">
                      <div className="text-xs font-medium text-[#F87171]">Absent</div>
                      <div className="text-2xl font-bold text-[#F87171] mt-1 tabular-nums">{attendanceSummary.absent_count}</div>
                    </div>
                    <div className="p-3 rounded-lg bg-[#FBBF24]/10 border border-[#FBBF24]/35 text-center">
                      <div className="text-xs font-medium text-[#FBBF24]">Pending</div>
                      <div className="text-2xl font-bold text-[#FBBF24] mt-1 tabular-nums">{attendanceSummary.pending_count}</div>
                    </div>
                    <div className="p-3 rounded-lg bg-[#818CF8]/10 border border-[#818CF8]/35 text-center">
                      <div className="text-xs font-medium text-[#A5B4FC]">Review Req.</div>
                      <div className="text-2xl font-bold text-[#A5B4FC] mt-1 tabular-nums">{attendanceSummary.review_required_count}</div>
                    </div>
                    <div className="p-3 rounded-lg bg-[#60A5FA]/10 border border-[#60A5FA]/35 text-center">
                      <div className="text-xs font-medium text-[#60A5FA]">Attendance %</div>
                      <div className="text-2xl font-bold text-[#60A5FA] mt-1 tabular-nums">{attendanceSummary.attendance_percentage}%</div>
                    </div>
                  </div>

                  {/* Filter Pills */}
                  <div className="flex items-center justify-between gap-2 flex-wrap text-sm pt-1">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-[#94A3B8] text-[13px] mr-1">Filter:</span>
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
                          className={`px-3 py-1.5 rounded-lg text-[13px] border transition-colors ${
                            attendanceFilter === tab.key
                              ? "bg-[#202C42] border-[#60A5FA] text-[#F1F5F9] font-semibold"
                              : "bg-[#101625] border-[#303D52] text-[#B8C4D6] hover:text-[#F1F5F9]"
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleOpenAttendance(attendanceSession)}
                      className="np-btn np-btn-sm np-btn-secondary"
                    >
                      <RefreshCw className="w-3.5 h-3.5" /> Refresh
                    </button>
                  </div>

                  {/* Student Table */}
                  <div className="np-table-wrap">
                    <div className="max-h-72 overflow-y-auto">
                      <table className="np-table">
                        <thead className="sticky top-0 z-10">
                          <tr>
                            <th>Roll Number</th>
                            <th>Student Name</th>
                            <th>Verification</th>
                            <th>Attendance</th>
                            <th>First Verified</th>
                            <th className="text-right">Review Action</th>
                          </tr>
                        </thead>
                        <tbody>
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
                                <tr key={rec.attendance_id}>
                                  <td className="font-mono font-semibold text-[#F1F5F9]">{rec.canonical_roll_number}</td>
                                  <td className="text-[#F1F5F9] font-medium">{rec.student_name}</td>
                                  <td className="text-[13px]">
                                    {rec.verification_method === "ARCFACE_AUTOMATIC" ? (
                                      <span className="text-[#34D399] flex items-center gap-1.5 font-medium">
                                        <CheckCircle2 className="w-4 h-4" /> ArcFace ({Math.round((rec.verification_confidence || 0) * 100)}%)
                                      </span>
                                    ) : rec.verification_method === "MANUAL_PROCTOR_OVERRIDE" ? (
                                      <span className="text-[#60A5FA] font-medium" title={rec.manual_review_reason || ""}>
                                        Manual Override
                                      </span>
                                    ) : (
                                      <span className="text-[#94A3B8]">Unverified</span>
                                    )}
                                  </td>
                                  <td>
                                    <span
                                      className={`np-badge ${
                                        isPres
                                          ? "np-badge-success"
                                          : isAbs
                                          ? "np-badge-danger"
                                          : isRev
                                          ? "bg-[#818CF8]/15 border-[#818CF8]/45 text-[#A5B4FC]"
                                          : isPend
                                          ? "np-badge-warning"
                                          : "np-badge-neutral"
                                      }`}
                                    >
                                      {rec.attendance_status}
                                    </span>
                                  </td>
                                  <td className="text-[#B8C4D6] text-[13px]">
                                    {rec.first_verified_at ? fmt(rec.first_verified_at) : "Not recorded"}
                                  </td>
                                  <td className="text-right">
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setManualReviewStudent(rec);
                                        setManualReviewStatus(rec.attendance_status === "PRESENT" ? "REVIEW_REQUIRED" : "PRESENT");
                                        setManualReviewReason("");
                                        setManualReviewError("");
                                      }}
                                      className="np-btn np-btn-sm np-btn-secondary"
                                    >
                                      Review
                                    </button>
                                  </td>
                                </tr>
                              );
                            })}
                          {(!attendanceSummary.records || attendanceSummary.records.length === 0) && (
                            <tr>
                              <td colSpan={6} className="p-6 text-center text-[#94A3B8]">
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
                    <div className="p-4 bg-[#101625] border border-[#303D52] space-y-3 rounded-xl">
                      <div className="flex items-center justify-between border-b border-[#303D52] pb-2.5">
                        <h4 className="np-card-title text-[#34D399] flex items-center gap-2">
                          <UserCog className="w-4 h-4" /> Manual Attendance Override: {manualReviewStudent.student_name} (<span className="font-mono">{manualReviewStudent.canonical_roll_number}</span>)
                        </h4>
                        <button
                          type="button"
                          onClick={() => setManualReviewStudent(null)}
                          className="p-1 text-[#94A3B8] hover:text-[#F1F5F9] text-sm"
                        >
                          ✕
                        </button>
                      </div>

                      {manualReviewError && (
                        <div className="p-3 rounded-lg bg-[#F87171]/15 border border-[#F87171]/45 text-[#F87171] text-sm flex items-center gap-2">
                          <AlertTriangle className="w-4 h-4 shrink-0" />
                          <span>{manualReviewError}</span>
                        </div>
                      )}

                      <form onSubmit={handleManualReviewSubmit} className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                        <div>
                          <label className="np-label">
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
                          <label className="np-label">
                            Mandatory Audit Reason (min 3 chars)
                          </label>
                          <div className="flex gap-2.5">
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
                              className="np-btn bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold shrink-0"
                            >
                              {manualReviewSubmitting ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Check className="w-4 h-4" />}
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
              <div className="pt-3.5 border-t border-[#303D52] flex justify-end">
                <button
                  type="button"
                  onClick={() => setAttendanceSession(null)}
                  className="np-btn np-btn-secondary"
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setEditScheduleSession(null);
            }}
          >
            <form
              onSubmit={handleSaveSchedule}
              className="np-modal w-full max-w-2xl space-y-4 relative max-h-[90vh] overflow-y-auto"
            >
              <div className="flex items-center justify-between pb-3.5 border-b border-[#303D52] sticky top-0 bg-[#151D2E] z-10 -mt-2 pt-2">
                <div>
                  <h3 className="np-section-title flex items-center gap-2">
                    <CalendarClock className="w-5 h-5 text-[#34D399]" /> Edit Examination Session
                  </h3>
                  <p className="text-[13px] text-[#94A3B8] mt-0.5">
                    <span className="font-mono">{editScheduleSession.session_code}</span> · {editScheduleSession.course_code || "EXAM"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setEditScheduleSession(null)}
                  className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="space-y-4 text-sm">
                {/* Title */}
                <div>
                  <label className="np-label">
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
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                  <div>
                    <label className="np-label">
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
                    <label className="np-label">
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
                    <label className="np-label">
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
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 items-center">
                  <div>
                    <label className="np-label">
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
                    <label className="flex items-center gap-2.5 cursor-pointer text-sm text-[#F1F5F9]">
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
                        className="rounded border-[#303D52]"
                      />
                      <span>Overnight session (ends next calendar day)</span>
                    </label>
                    {editOvernight && (
                      <div className="mt-2.5">
                        <label className="np-label">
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
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <div>
                    <label className="np-label">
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
                    <label className="np-label">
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
                <div className="pt-3 border-t border-[#303D52] space-y-2.5">
                  <div className="flex items-center justify-between">
                    <label className="text-sm font-medium text-[#F1F5F9] flex items-center gap-1.5">
                      <Users className="w-4 h-4 text-[#60A5FA]" /> Registered Student Participants *
                      <span className="text-[#60A5FA] font-semibold ml-1">
                        ({editSelectedStudentIds.length} selected)
                      </span>
                    </label>
                    <div className="flex gap-3 text-[13px]">
                      <button
                        type="button"
                        onClick={() => setEditSelectedStudentIds(students.map((s) => s.id))}
                        className="text-[#60A5FA] hover:underline font-medium"
                      >
                        Select All
                      </button>
                      <span className="text-[#303D52]">|</span>
                      <button
                        type="button"
                        onClick={() => setEditSelectedStudentIds([])}
                        className="text-[#B8C4D6] hover:underline font-medium"
                      >
                        Clear
                      </button>
                    </div>
                  </div>

                  <div className="relative">
                    <Search className="w-4 h-4 absolute left-3.5 top-3.5 text-[#94A3B8]" />
                    <input
                      value={editStudentSearch}
                      onChange={(e) => setEditStudentSearch(e.target.value)}
                      placeholder="Filter student roster by name, number, program..."
                      className={`${inputStyle} pl-10`}
                    />
                  </div>

                  {loadingEditDetails ? (
                    <div className="p-4 text-center text-sm text-[#94A3B8] flex items-center justify-center gap-2">
                      <RefreshCw className="w-4 h-4 animate-spin" /> Loading enrolled participants...
                    </div>
                  ) : (
                    <div className="max-h-48 overflow-y-auto border border-[#303D52] rounded-lg divide-y divide-[#303D52] bg-[#101625]">
                      {editFilteredStudents.map((st) => {
                        const isSelected = editSelectedStudentIds.includes(st.id);
                        return (
                          <div
                            key={st.id}
                            onClick={() => toggleEditStudent(st.id)}
                            className={`p-3 flex items-center justify-between cursor-pointer transition-colors text-sm ${
                              isSelected ? "bg-[#202C42] text-[#F1F5F9]" : "hover:bg-[#202C42]/50 text-[#B8C4D6]"
                            }`}
                          >
                            <div className="flex items-center gap-3">
                              <input
                                type="checkbox"
                                checked={isSelected}
                                onChange={() => {}}
                                className="rounded border-[#303D52]"
                              />
                              <div>
                                <div className="font-semibold text-[#F1F5F9]">{st.full_name}</div>
                                <div className="text-[13px] text-[#94A3B8]">
                                  <span className="font-mono">{st.student_number}</span> · {st.department} · {st.program}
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
                  <div className="p-3 rounded-lg bg-[#101625] border border-[#303D52] text-[13px] text-[#B8C4D6]">
                    <span className="text-[#94A3B8]">Updated Window:</span>{" "}
                    <strong className="text-[#34D399]">
                      {editDate} {editStartTime} → {editOvernight && editEndDate ? editEndDate : editDate} {editEndTime} ({editTimezone})
                    </strong>
                  </div>
                )}
              </div>

              <div className="pt-3.5 border-t border-[#303D52] flex justify-end gap-3 sticky bottom-0 bg-[#151D2E] pb-2 -mb-2">
                <button
                  type="button"
                  onClick={() => setEditScheduleSession(null)}
                  className="np-btn np-btn-secondary"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingSchedule || loadingEditDetails}
                  className="np-btn bg-[#059669] hover:bg-[#047857] text-[#F1F5F9] font-semibold"
                >
                  {savingSchedule && <RefreshCw className="w-4 h-4 animate-spin" />}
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
            className="fixed inset-0 z-50 flex items-start justify-center pt-6 md:pt-10 pb-6 overflow-y-auto bg-[#0D101B]/80 backdrop-blur-sm p-4"
            onClick={(e) => {
              if (e.target === e.currentTarget) setShowExamModal(false);
            }}
          >
            <form
              onSubmit={handleCreateExam}
              className="np-modal w-full max-w-md space-y-4 relative"
            >
              <div className="flex items-center justify-between pb-3 border-b border-[#303D52]">
              <h3 className="np-section-title flex items-center gap-2">
                <GraduationCap className="w-5 h-5 text-[#60A5FA]" /> Create New Examination
              </h3>
              <button
                type="button"
                onClick={() => setShowExamModal(false)}
                className="p-1.5 text-[#94A3B8] hover:text-[#F1F5F9] rounded-lg hover:bg-[#202C42]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div>
              <label className="np-label">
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
              <label className="np-label">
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
              <label className="np-label">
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

            <div className="pt-3 border-t border-[#303D52] flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setShowExamModal(false)}
                className="np-btn np-btn-secondary"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={creatingExam}
                className="np-btn np-btn-primary font-semibold"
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
