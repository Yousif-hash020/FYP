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
    <div className="min-h-screen bg-[#0D101B] text-[#F1F5F9] flex flex-col items-center justify-center p-4 relative overflow-hidden">
      <div className="w-full max-w-md z-10 space-y-6">
        {/* Header */}
        <div className="text-center space-y-2">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl border border-[#303D52] bg-[#151D2E] mb-2">
            <ShieldCheck className="w-6 h-6 text-[#60A5FA]" />
          </div>
          <h1 className="text-[28px] font-bold tracking-tight text-[#F1F5F9]">
            Neuro<span className="text-[#60A5FA]">Proctor</span>
          </h1>
          <p className="text-[13px] text-[#B8C4D6]">
            Invigilator Account Activation
          </p>
        </div>

        {/* Card */}
        <div className="np-card space-y-5">
          {loading ? (
            <div className="py-12 text-center text-sm text-[#94A3B8] animate-pulse">
              Verifying security token...
            </div>
          ) : loadError ? (
            <div className="space-y-4 py-4 text-center">
              <div className="inline-flex p-3 rounded-full bg-[#F87171]/15 border border-[#F87171]/35 text-[#F87171]">
                <AlertTriangle className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-semibold text-[#F1F5F9]">
                Invitation Verification Failed
              </h2>
              <p className="text-sm text-[#B8C4D6] leading-relaxed">
                {loadError}
              </p>
              <div className="pt-2">
                <Link
                  to="/login"
                  className="np-btn np-btn-secondary"
                >
                  Return to Sign In
                </Link>
              </div>
            </div>
          ) : success ? (
            <div className="space-y-4 py-4 text-center">
              <div className="inline-flex p-3 rounded-full bg-[#34D399]/15 border border-[#34D399]/35 text-[#34D399]">
                <CheckCircle className="w-6 h-6" />
              </div>
              <h2 className="text-lg font-semibold text-[#F1F5F9]">
                Account Successfully Activated
              </h2>
              <p className="text-sm text-[#B8C4D6] leading-relaxed">
                Your password has been securely stored with Argon2id encryption. You can now access your assigned examination sessions.
              </p>
              <div className="pt-4">
                <button
                  onClick={() => navigate("/login")}
                  className="w-full np-btn np-btn-primary np-btn-lg"
                >
                  Proceed to Sign In
                </button>
              </div>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Invigilator details summary */}
              <div className="p-3.5 bg-[#101625] border border-[#303D52] rounded-lg space-y-1.5 text-sm">
                <div className="flex items-center gap-2 text-[#F1F5F9]">
                  <User className="w-4 h-4 text-[#60A5FA]" />
                  <span className="font-semibold">{invitation?.full_name}</span>
                </div>
                <div className="flex items-center gap-2 text-[#B8C4D6]">
                  <Mail className="w-4 h-4 text-[#94A3B8]" />
                  <span>{invitation?.email}</span>
                </div>
              </div>

              {submitError && (
                <div className="p-3.5 rounded-lg bg-[#F87171]/15 border border-[#F87171]/40 text-[#F87171] text-sm">
                  {submitError}
                </div>
              )}

              {/* Password field */}
              <div className="space-y-1.5">
                <label className="np-label">
                  Choose Account Password
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    placeholder="Minimum 12 characters"
                    className="np-input pr-11"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-3 text-[#94A3B8] hover:text-[#F1F5F9]"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Confirm password field */}
              <div className="space-y-1.5">
                <label className="np-label">
                  Confirm Password
                </label>
                <input
                  type={showPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  placeholder="Re-enter password"
                  className="np-input"
                />
              </div>

              {/* Password complexity checklist */}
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
                  At least one numeric digit (0-9)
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

              {/* Submit button */}
              <button
                type="submit"
                disabled={!isFormValid || submitting}
                className="w-full np-btn np-btn-primary np-btn-lg"
              >
                <Lock className="w-4 h-4" />
                {submitting ? "Activating Account..." : "Set Password & Activate"}
              </button>
            </form>
          )}
        </div>

        {/* Footer */}
        <div className="text-center text-xs text-[#94A3B8]">
          Secured with Argon2id cryptographic password hashing
        </div>
      </div>
    </div>
  );
}
