import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  CheckCircle,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  ShieldCheck,
  User,
  AlertTriangle,
} from "lucide-react";
import {
  acceptInvitation,
  getInvitationDetails,
} from "../services/invigilatorService";
import { apiErrorMessage } from "../services/httpClient";

export default function AcceptInvitation() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [invitation, setInvitation] = useState(null);
  const [loadError, setLoadError] = useState("");

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (!token) {
      setLoadError("No invitation token found in the URL. Please use the activation link sent to your email.");
      setLoading(false);
      return;
    }

    let isMounted = true;
    (async () => {
      try {
        const details = await getInvitationDetails(token);
        if (isMounted) {
          setInvitation(details);
        }
      } catch (err) {
        if (isMounted) {
          setLoadError(apiErrorMessage(err));
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    })();

    return () => {
      isMounted = false;
    };
  }, [token]);

  // Client-side password complexity checks
  const hasMinLength = password.length >= 12;
  const hasUpper = /[A-Z]/.test(password);
  const hasLower = /[a-z]/.test(password);
  const hasDigit = /[0-9]/.test(password);
  const hasSymbol = /[^A-Za-z0-9]/.test(password);
  const passwordsMatch = password && password === confirmPassword;
  const isFormValid =
    hasMinLength && hasUpper && hasLower && hasDigit && hasSymbol && passwordsMatch;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isFormValid || submitting) return;

    setSubmitting(true);
    setSubmitError("");
    try {
      await acceptInvitation(token, password);
      setSuccess(true);
    } catch (err) {
      setSubmitError(apiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-black flex flex-col items-center justify-center p-4 relative overflow-hidden">
      {/* Background aesthetics */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(255,255,255,0.03)_0,transparent_70%)] pointer-events-none" />

      <div className="w-full max-w-md z-10 space-y-6">
        {/* Header */}
        <div className="text-center space-y-2">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-full border border-white/20 bg-white/5 mb-2">
            <ShieldCheck className="w-6 h-6 text-white" />
          </div>
          <h1
            className="text-2xl font-bold tracking-widest uppercase text-white"
            style={{ fontFamily: "'Space Grotesk', sans-serif" }}
          >
            NeuroProctor
          </h1>
          <p className="text-xs text-white/60 tracking-[0.2em] uppercase">
            Invigilator Account Activation
          </p>
        </div>

        {/* Card */}
        <div className="glass-panel p-6 border-white/10 space-y-5">
          {loading ? (
            <div className="py-12 text-center text-xs uppercase tracking-widest text-white/50 animate-pulse font-mono">
              Verifying security token...
            </div>
          ) : loadError ? (
            <div className="space-y-4 py-4 text-center">
              <div className="inline-flex p-3 rounded-full bg-red-500/10 border border-red-500/20 text-red-400">
                <AlertTriangle className="w-6 h-6" />
              </div>
              <h2 className="text-sm uppercase tracking-widest font-semibold text-white">
                Invitation Verification Failed
              </h2>
              <p className="text-xs text-white/60 leading-relaxed font-mono">
                {loadError}
              </p>
              <div className="pt-2">
                <Link
                  to="/login"
                  className="inline-block glass-button px-5 py-2 text-xs uppercase tracking-widest border border-white/20 text-white"
                >
                  Return to Sign In
                </Link>
              </div>
            </div>
          ) : success ? (
            <div className="space-y-4 py-4 text-center">
              <div className="inline-flex p-3 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
                <CheckCircle className="w-6 h-6" />
              </div>
              <h2 className="text-sm uppercase tracking-widest font-semibold text-white">
                Account Successfully Activated
              </h2>
              <p className="text-xs text-white/70 leading-relaxed font-mono">
                Your password has been securely stored with Argon2id encryption. You can now access your assigned examination sessions.
              </p>
              <div className="pt-4">
                <button
                  onClick={() => navigate("/login")}
                  className="w-full glass-button py-2.5 text-xs uppercase tracking-widest border border-white/20 bg-white text-black font-semibold hover:bg-white/90"
                >
                  Proceed to Sign In
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Invigilator details summary */}
              <div className="p-3 bg-white/5 border border-white/10 rounded space-y-1.5 text-xs font-mono">
                <div className="flex items-center gap-2 text-white/80">
                  <User className="w-3.5 h-3.5 text-white/50" />
                  <span className="font-semibold">{invitation?.full_name}</span>
                </div>
                <div className="flex items-center gap-2 text-white/60">
                  <Mail className="w-3.5 h-3.5 text-white/50" />
                  <span>{invitation?.email}</span>
                </div>
              </div>

              {submitError && (
                <div className="p-3 bg-red-950/40 border border-red-500/30 text-red-300 text-xs font-mono">
                  {submitError}
                </div>
              )}

              {/* Password field */}
              <div className="space-y-1.5">
                <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/60 block">
                  Choose Account Password
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    placeholder="Minimum 12 characters"
                    className="w-full bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-white/60 pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-2.5 text-white/40 hover:text-white"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Confirm password field */}
              <div className="space-y-1.5">
                <label className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/60 block">
                  Confirm Password
                </label>
                <input
                  type={showPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  placeholder="Re-enter password"
                  className="w-full bg-black border border-white/20 px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-white/60"
                />
              </div>

              {/* Password complexity checklist */}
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
                  At least one numeric digit (0-9)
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

              {/* Submit button */}
              <button
                type="submit"
                disabled={!isFormValid || submitting}
                className="w-full glass-button py-2.5 text-xs uppercase tracking-widest border border-white/20 text-white font-semibold disabled:opacity-40 disabled:cursor-not-allowed hover:bg-white/10 transition-colors flex items-center justify-center gap-2"
              >
                <Lock className="w-3.5 h-3.5" />
                {submitting ? "Activating Account..." : "Set Password & Activate"}
              </button>
            </form>
          )}
        </div>

        {/* Footer */}
        <div className="text-center text-[10px] text-white/40 font-mono tracking-wider">
          Secured with Argon2id cryptographic password hashing
        </div>
      </div>
    </div>
  );
}
