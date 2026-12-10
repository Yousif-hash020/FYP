import React, { useContext, useEffect, useState } from "react";
import {
  Building2,
  Calendar,
  CheckCircle,
  Clock,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  Shield,
  User,
  UserCircle2,
  AlertTriangle,
} from "lucide-react";
import { AuthContext } from "../context/AuthContext";
import { changePassword, getAssignedSessions } from "../services/invigilatorService";
import { apiErrorMessage } from "../services/httpClient";

const Profile = () => {
  const { user } = useContext(AuthContext);

  const isInvigilator = user?.role === "invigilator";

  // Assigned sessions state
  const [sessions, setSessions] = useState([]);
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [sessionsError, setSessionsError] = useState("");

  // Change password state
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [submittingPw, setSubmittingPw] = useState(false);
  const [pwError, setPwError] = useState("");
  const [pwSuccess, setPwSuccess] = useState("");

  useEffect(() => {
    if (isInvigilator && user?.id) {
      setLoadingSessions(true);
      setSessionsError("");
      getAssignedSessions(user.id)
        .then((data) => setSessions(data))
        .catch((err) => setSessionsError(apiErrorMessage(err)))
        .finally(() => setLoadingSessions(false));
    }
  }, [isInvigilator, user?.id]);

  // Client-side password validation
  const hasMinLength = newPassword.length >= 12;
  const hasUpper = /[A-Z]/.test(newPassword);
  const hasLower = /[a-z]/.test(newPassword);
  const hasDigit = /[0-9]/.test(newPassword);
  const hasSymbol = /[^A-Za-z0-9]/.test(newPassword);
  const passwordsMatch = newPassword && newPassword === confirmPassword;
  const isPwFormValid =
    hasMinLength && hasUpper && hasLower && hasDigit && hasSymbol && passwordsMatch && currentPassword;

  const handlePasswordSubmit = async (e) => {
    e.preventDefault();
    if (!isPwFormValid || submittingPw) return;

    setSubmittingPw(true);
    setPwError("");
    setPwSuccess("");
    try {
      const res = await changePassword(currentPassword, newPassword);
      setPwSuccess(res.message || "Password changed successfully.");
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setPwError(apiErrorMessage(err));
    } finally {
      setSubmittingPw(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="np-page-title flex items-center gap-3">
          <UserCircle2 className="w-7 h-7 text-[#60A5FA]" />
          Identity Profile
        </h1>
        <p className="text-[13px] text-[#B8C4D6] mt-1">
          Verified institutional identity claims and access credentials
        </p>
      </div>

      {/* Main Profile Claims Card */}
      <div className="np-card space-y-5">
        <div className="flex gap-3 items-center border-b border-[#303D52] pb-4">
          <Building2 className="w-5 h-5 text-[#60A5FA] shrink-0" />
          <p className="text-sm text-[#B8C4D6]">
            {isInvigilator
              ? "Invigilator identity and institutional credentials managed under secure RBAC governance."
              : "Name and email are managed by your university identity provider."}
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <p className="text-[13px] font-medium text-[#94A3B8] mb-1.5">
              Display Name
            </p>
            <div className="bg-[#0D101B] border border-[#303D52] rounded-lg py-3 px-4 text-sm text-[#F1F5F9] flex items-center gap-3">
              <User className="w-4 h-4 text-[#60A5FA]" />
              {user?.name || user?.display_name || "Unavailable"}
            </div>
          </div>

          <div>
            <p className="text-[13px] font-medium text-[#94A3B8] mb-1.5">
              Email Address
            </p>
            <div className="bg-[#0D101B] border border-[#303D52] rounded-lg py-3 px-4 text-sm text-[#F1F5F9] flex items-center gap-3">
              <Mail className="w-4 h-4 text-[#60A5FA]" />
              {user?.email || "Not supplied by identity provider"}
            </div>
          </div>
        </div>

        <div>
          <p className="text-[13px] font-medium text-[#94A3B8] mb-1.5">
            Institutional Role
          </p>
          <div className="bg-[#0D101B] border border-[#303D52] rounded-lg py-3 px-4 text-sm text-[#F1F5F9] flex items-center gap-3 capitalize">
            <Shield className="w-4 h-4 text-[#60A5FA]" />
            {user?.role || "Student"}
          </div>
        </div>
      </div>

      {/* Invigilator Assigned Sessions Card */}
      {isInvigilator && (
        <div className="np-card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#303D52] pb-4">
            <h2 className="np-section-title flex items-center gap-2">
              <Calendar className="w-5 h-5 text-[#60A5FA]" />
              Assigned Examination Sessions ({sessions.length})
            </h2>
            <span className="text-[13px] text-[#94A3B8]">
              Strict Assignment Boundary Enforced
            </span>
          </div>

          {loadingSessions ? (
            <div className="p-8 text-center text-sm text-[#94A3B8] animate-pulse">
              Loading assigned sessions...
            </div>
          ) : sessionsError ? (
            <div className="p-4 rounded-lg bg-[#F87171]/15 border border-[#F87171]/40 text-[#F87171] text-sm">
              {sessionsError}
            </div>
          ) : sessions.length === 0 ? (
            <div className="p-8 text-center border border-[#303D52] rounded-lg bg-[#101625]">
              <p className="text-sm text-[#B8C4D6]">
                No examination sessions currently assigned to your account.
              </p>
              <p className="text-[13px] text-[#94A3B8] mt-1">
                University Administrators can assign examination sessions to your staff profile.
              </p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {sessions.map((sess) => (
                <div
                  key={sess.id}
                  className="p-4 bg-[#101625] border border-[#303D52] rounded-lg flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-sm"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-semibold text-[#F1F5F9]">{sess.session_code}</span>
                      <span className="np-badge np-badge-neutral">
                        {sess.type}
                      </span>
                      <span className="text-[13px] text-[#94A3B8]">
                        {sess.course_code}
                      </span>
                    </div>
                    <div className="text-[#F1F5F9] font-medium">{sess.exam_title || sess.title}</div>
                    {sess.student_name && (
                      <div className="text-[#B8C4D6] text-[13px]">
                        Student: {sess.student_name} ({sess.student_number})
                      </div>
                    )}
                  </div>

                  <div className="sm:text-right text-[13px] text-[#B8C4D6] space-y-1">
                    <div className="flex items-center gap-1.5 sm:justify-end">
                      <Clock className="w-4 h-4 text-[#94A3B8]" />
                      <span>{sess.duration_minutes} mins</span>
                    </div>
                    <div className="text-xs font-semibold text-[#94A3B8]">
                      Status: <span className="text-[#F1F5F9]">{sess.status}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Change Password Card */}
      <div className="np-card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#303D52] pb-4">
          <h2 className="np-section-title flex items-center gap-2">
            <KeyRound className="w-5 h-5 text-[#60A5FA]" />
            Security &amp; Password Update
          </h2>
          <span className="text-[13px] text-[#94A3B8]">
            Argon2id Hashing
          </span>
        </div>

        {pwError && (
          <div className="p-3.5 rounded-lg bg-[#F87171]/15 border border-[#F87171]/40 text-[#F87171] text-sm">
            {pwError}
          </div>
        )}
        {pwSuccess && (
          <div className="p-3.5 rounded-lg bg-[#34D399]/15 border border-[#34D399]/40 text-[#34D399] text-sm flex items-center gap-2">
            <CheckCircle className="w-4 h-4" />
            {pwSuccess}
          </div>
        )}

        <form onSubmit={handlePasswordSubmit} className="space-y-4">
          <div>
            <label className="np-label">
              Current Password
            </label>
            <input
              type={showPw ? "text" : "password"}
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter current password"
              className="np-input"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="np-label">
                New Password
              </label>
              <div className="relative">
                <input
                  type={showPw ? "text" : "password"}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 12 characters"
                  className="np-input pr-11"
                />
                <button
                  type="button"
                  onClick={() => setShowPw(!showPw)}
                  className="absolute right-3.5 top-3 text-[#94A3B8] hover:text-[#F1F5F9]"
                >
                  {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div>
              <label className="np-label">
                Confirm New Password
              </label>
              <input
                type={showPw ? "text" : "password"}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="np-input"
              />
            </div>
          </div>

          {/* Complexity Checklist */}
          {newPassword && (
            <div className="p-3.5 bg-[#101625] border border-[#303D52] rounded-lg space-y-1.5 text-[13px]">
              <div className={`flex items-center gap-2 ${hasMinLength ? "text-[#34D399]" : "text-[#94A3B8]"}`}>
                <span className="w-2 h-2 rounded-full bg-current" />
                At least 12 characters
              </div>
              <div className={`flex items-center gap-2 ${hasUpper && hasLower ? "text-[#34D399]" : "text-[#94A3B8]"}`}>
                <span className="w-2 h-2 rounded-full bg-current" />
                Uppercase and lowercase letters
              </div>
              <div className={`flex items-center gap-2 ${hasDigit ? "text-[#34D399]" : "text-[#94A3B8]"}`}>
                <span className="w-2 h-2 rounded-full bg-current" />
                At least one digit (0-9)
              </div>
              <div className={`flex items-center gap-2 ${hasSymbol ? "text-[#34D399]" : "text-[#94A3B8]"}`}>
                <span className="w-2 h-2 rounded-full bg-current" />
                At least one special character
              </div>
              <div className={`flex items-center gap-2 ${passwordsMatch ? "text-[#34D399]" : "text-[#94A3B8]"}`}>
                <span className="w-2 h-2 rounded-full bg-current" />
                Passwords match
              </div>
            </div>
          )}

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={!isPwFormValid || submittingPw}
              className="np-btn np-btn-primary np-btn-lg"
            >
              <Lock className="w-4 h-4" />
              {submittingPw ? "Updating Password..." : "Update Password"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default Profile;
