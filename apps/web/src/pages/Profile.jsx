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
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1
          className="text-2xl font-bold text-white tracking-widest uppercase flex items-center gap-3"
          style={{ fontFamily: "'Space Grotesk', sans-serif" }}
        >
          <UserCircle2 className="w-6 h-6 text-white/70" />
          Identity Profile
        </h1>
        <p className="text-xs text-gray-400 tracking-[0.2em] uppercase mt-1">
          Verified institutional identity claims & access credentials
        </p>
      </div>

      {/* Main Profile Claims Card */}
      <div className="glass-panel p-6 border-white/10 space-y-5">
        <div className="flex gap-4 items-center border-b border-white/10 pb-5">
          <Building2 className="w-6 h-6 text-white/50" />
          <p className="text-[10px] leading-5 tracking-wider text-white/50 font-mono">
            {isInvigilator
              ? "Invigilator identity and institutional credentials managed under secure RBAC governance."
              : "Name and email are managed by your university identity provider."}
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/50 mb-2">
              Display Name
            </p>
            <div className="bg-black/50 border border-white/20 clip-chamfer py-3 px-4 text-[11px] tracking-widest text-white font-mono flex items-center gap-3">
              <User className="w-4 h-4 text-white/50" />
              {user?.name || user?.display_name || "Unavailable"}
            </div>
          </div>

          <div>
            <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/50 mb-2">
              Email Address
            </p>
            <div className="bg-black/50 border border-white/20 clip-chamfer py-3 px-4 text-[11px] tracking-widest text-white font-mono flex items-center gap-3">
              <Mail className="w-4 h-4 text-white/50" />
              {user?.email || "Not supplied by identity provider"}
            </div>
          </div>
        </div>

        <div>
          <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/50 mb-2">
            Institutional Role
          </p>
          <div className="bg-black/50 border border-white/20 clip-chamfer py-3 px-4 text-[11px] tracking-widest text-white font-mono flex items-center gap-3 uppercase">
            <Shield className="w-4 h-4 text-white/50" />
            {user?.role || "Student"}
          </div>
        </div>
      </div>

      {/* Invigilator Assigned Sessions Card */}
      {isInvigilator && (
        <div className="glass-panel p-6 border-white/10 space-y-4">
          <div className="flex items-center justify-between border-b border-white/10 pb-4">
            <h2 className="text-sm font-bold uppercase tracking-widest text-white flex items-center gap-2">
              <Calendar className="w-4 h-4 text-white/70" />
              Assigned Examination Sessions ({sessions.length})
            </h2>
            <span className="text-[10px] font-mono text-white/40 uppercase">
              Strict Assignment Boundary Enforced
            </span>
          </div>

          {loadingSessions ? (
            <div className="p-8 text-center text-xs text-white/40 font-mono uppercase tracking-widest animate-pulse">
              Loading assigned sessions...
            </div>
          ) : sessionsError ? (
            <div className="p-3 bg-red-950/40 border border-red-500/30 text-red-300 text-xs font-mono">
              {sessionsError}
            </div>
          ) : sessions.length === 0 ? (
            <div className="p-8 text-center border border-white/10 rounded bg-white/[0.01]">
              <p className="text-xs text-white/50 font-mono">
                No examination sessions currently assigned to your account.
              </p>
              <p className="text-[10px] text-white/30 font-mono mt-1">
                University Administrators can assign examination sessions to your staff profile.
              </p>
            </div>
          ) : (
            <div className="space-y-2">
              {sessions.map((sess) => (
                <div
                  key={sess.id}
                  className="p-3 bg-white/5 border border-white/10 rounded flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 font-mono text-xs"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-white">{sess.session_code}</span>
                      <span className="text-[10px] px-1.5 py-0.2 rounded uppercase bg-white/10 text-white/60">
                        {sess.type}
                      </span>
                      <span className="text-[10px] text-white/40">
                        {sess.course_code}
                      </span>
                    </div>
                    <div className="text-white/70 text-[11px]">{sess.exam_title || sess.title}</div>
                    {sess.student_name && (
                      <div className="text-white/40 text-[10px]">
                        Student: {sess.student_name} ({sess.student_number})
                      </div>
                    )}
                  </div>

                  <div className="text-right text-[11px] text-white/50 space-y-0.5">
                    <div className="flex items-center gap-1 sm:justify-end">
                      <Clock className="w-3 h-3 text-white/40" />
                      <span>{sess.duration_minutes} mins</span>
                    </div>
                    <div className="text-[10px] uppercase text-white/40">
                      Status: {sess.status}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Change Password Card */}
      <div className="glass-panel p-6 border-white/10 space-y-4">
        <div className="flex items-center justify-between border-b border-white/10 pb-4">
          <h2 className="text-sm font-bold uppercase tracking-widest text-white flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-white/70" />
            Security & Password Update
          </h2>
          <span className="text-[10px] font-mono text-white/40 uppercase">
            Argon2id Hashing
          </span>
        </div>

        {pwError && (
          <div className="p-3 bg-red-950/40 border border-red-500/30 text-red-300 text-xs font-mono">
            {pwError}
          </div>
        )}
        {pwSuccess && (
          <div className="p-3 bg-emerald-950/40 border border-emerald-500/30 text-emerald-300 text-xs font-mono flex items-center gap-2">
            <CheckCircle className="w-4 h-4" />
            {pwSuccess}
          </div>
        )}

        <form onSubmit={handlePasswordSubmit} className="space-y-4">
          <div className="space-y-1">
            <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/60 block">
              Current Password
            </label>
            <input
              type={showPw ? "text" : "password"}
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter current password"
              className="w-full bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-white/60"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/60 block">
                New Password
              </label>
              <div className="relative">
                <input
                  type={showPw ? "text" : "password"}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 12 characters"
                  className="w-full bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-white/60 pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPw(!showPw)}
                  className="absolute right-3 top-2.5 text-white/40 hover:text-white"
                >
                  {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <div className="space-y-1">
              <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/60 block">
                Confirm New Password
              </label>
              <input
                type={showPw ? "text" : "password"}
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Re-enter new password"
                className="w-full bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-white/60"
              />
            </div>
          </div>

          {/* Complexity Checklist */}
          {newPassword && (
            <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1 text-[11px] font-mono">
              <div className={`flex items-center gap-2 ${hasMinLength ? "text-emerald-400" : "text-white/40"}`}>
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                At least 12 characters
              </div>
              <div className={`flex items-center gap-2 ${hasUpper && hasLower ? "text-emerald-400" : "text-white/40"}`}>
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                Uppercase and lowercase letters
              </div>
              <div className={`flex items-center gap-2 ${hasDigit ? "text-emerald-400" : "text-white/40"}`}>
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                At least one digit (0-9)
              </div>
              <div className={`flex items-center gap-2 ${hasSymbol ? "text-emerald-400" : "text-white/40"}`}>
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                At least one special character
              </div>
              <div className={`flex items-center gap-2 ${passwordsMatch ? "text-emerald-400" : "text-white/40"}`}>
                <span className="w-1.5 h-1.5 rounded-full bg-current" />
                Passwords match
              </div>
            </div>
          )}

          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={!isPwFormValid || submittingPw}
              className="glass-button px-5 py-2 text-xs uppercase tracking-widest border border-white/20 bg-white text-black font-semibold hover:bg-white/90 disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2"
            >
              <Lock className="w-3.5 h-3.5" />
              {submittingPw ? "Updating Password..." : "Update Password"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default Profile;
