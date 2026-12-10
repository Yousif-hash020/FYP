import React, { useContext, useState } from "react";
import {
  AlertCircle,
  Building2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  LogIn,
  Mail,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";

const Login = () => {
  const { login, loginWithPassword, sessionError } = useContext(AuthContext);
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  const expired = searchParams.get("reason") === "session_expired";
  const returnTo = searchParams.get("return_to") || "/app/dashboard";

  const handleAdminSubmit = async (e) => {
    e.preventDefault();
    if (!email.trim() || !password) {
      setErrorMessage("Please enter both email and password.");
      return;
    }

    setSubmitting(true);
    setErrorMessage("");

    try {
      const sessionUser = await loginWithPassword(email.trim(), password);
      const normalizedRole = (sessionUser?.role || "").toLowerCase();
      if (normalizedRole === "invigilator") {
        const isAdminRoute =
          returnTo.includes("/admin") ||
          returnTo.includes("/exams") ||
          returnTo.includes("/settings");
        navigate(isAdminRoute ? "/app/dashboard" : returnTo, { replace: true });
      } else {
        navigate(returnTo, { replace: true });
      }
    } catch (err) {
      const respData = err.response?.data;
      if (respData?.code === "ACCOUNT_LOCKED") {
        setErrorMessage(
          respData.message ||
            "Account is temporarily locked due to multiple failed attempts. Try again in 15 minutes.",
        );
      } else if (respData?.code === "ACCOUNT_DISABLED") {
        setErrorMessage("This administrator account has been deactivated.");
      } else {
        setErrorMessage(
          respData?.message ||
            "Invalid email or password. Please verify your administrative credentials.",
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-[#0D101B] text-[#F1F5F9] relative overflow-hidden p-4 py-8">
      <div className="w-full max-w-md p-6 sm:p-8 rounded-xl border border-[#303D52] bg-[#151D2E] shadow-2xl relative z-10 flex flex-col justify-center my-auto">
        {/* Header */}
        <div className="text-center mb-6 shrink-0">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-[#202C42] border border-[#303D52] mb-3">
            <Terminal className="w-6 h-6 text-[#60A5FA]" />
          </div>
          <h1 className="text-[28px] font-bold text-[#F1F5F9] tracking-tight">
            Neuro<span className="text-[#60A5FA]">Proctor</span>
          </h1>
          <p className="text-[13px] text-[#B8C4D6] mt-1">
            Institutional Examination Portal Authentication
          </p>
        </div>

        {/* Alerts */}
        {(expired || sessionError) && (
          <div
            role="alert"
            className="mb-4 p-3.5 rounded-lg bg-[#FBBF24]/15 border border-[#FBBF24]/45 text-[#FBBF24] text-[13px] text-center"
          >
            {expired
              ? "Your session expired. Authenticate again to continue."
              : "The identity service is unavailable. Please try again."}
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="mb-4 p-3.5 rounded-lg bg-[#F87171]/15 border border-[#F87171]/45 text-[#F87171] text-[13px] flex items-start gap-2.5"
          >
            <AlertCircle className="w-4 h-4 text-[#F87171] shrink-0 mt-0.5" />
            <div className="flex-1">{errorMessage}</div>
          </div>
        )}

        {/* Admin Login Form */}
        <form onSubmit={handleAdminSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[#F1F5F9] mb-1.5">
              Admin Email
            </label>
            <div className="relative">
              <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#94A3B8]">
                <Mail className="w-4 h-4" />
              </div>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@demo.neuroproctor.edu"
                disabled={submitting}
                className="w-full min-h-11 pl-10 pr-3.5 py-2.5 rounded-lg bg-[#0D101B] border border-[#303D52] focus:border-[#60A5FA] focus:outline-none text-[#F1F5F9] text-sm placeholder:text-[#94A3B8] transition-colors"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-[#F1F5F9] mb-1.5">
              Password
            </label>
            <div className="relative">
              <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-[#94A3B8]">
                <Lock className="w-4 h-4" />
              </div>
              <input
                type={showPassword ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                disabled={submitting}
                className="w-full min-h-11 pl-10 pr-11 py-2.5 rounded-lg bg-[#0D101B] border border-[#303D52] focus:border-[#60A5FA] focus:outline-none text-[#F1F5F9] text-sm placeholder:text-[#94A3B8] transition-colors"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-[#94A3B8] hover:text-[#F1F5F9] transition-colors"
                title={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? (
                  <EyeOff className="w-4 h-4" />
                ) : (
                  <Eye className="w-4 h-4" />
                )}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full min-h-11 py-2.5 px-4 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-[#F1F5F9] text-sm font-semibold transition-colors flex items-center justify-center gap-2 mt-2"
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Authenticating...
              </>
            ) : (
              <>
                <LogIn className="w-4 h-4" />
                Sign In as Administrator
              </>
            )}
          </button>
        </form>

        {/* Divider */}
        <div className="relative my-6">
          <div className="absolute inset-0 flex items-center">
            <div className="w-full border-t border-[#303D52]"></div>
          </div>
          <div className="relative flex justify-center text-xs font-medium">
            <span className="bg-[#151D2E] px-3 text-[#94A3B8]">
              Institutional SSO
            </span>
          </div>
        </div>

        {/* SSO Option */}
        <div className="space-y-3">
          <button
            type="button"
            onClick={() => login(returnTo)}
            className="w-full min-h-11 py-2.5 px-4 rounded-lg bg-[#202C42] hover:bg-[#273650] border border-[#303D52] text-[#F1F5F9] text-sm font-medium transition-colors flex items-center justify-center gap-2"
          >
            <Building2 className="w-4 h-4 text-[#60A5FA]" />
            Continue with University SSO
          </button>
        </div>

        <div className="mt-5 text-center">
          <Link
            to="/register"
            className="text-[13px] text-[#60A5FA] hover:text-[#93C5FD] transition-colors font-medium"
          >
            Need institutional access?
          </Link>
        </div>

        <div className="mt-5 text-center border-t border-[#303D52] pt-4 shrink-0 flex items-center justify-center gap-2">
          <ShieldCheck className="w-4 h-4 text-[#34D399]" />
          <p className="text-xs text-[#94A3B8]">
            Protected by Argon2id &amp; Role-Based Access Governance
          </p>
        </div>
      </div>
    </div>
  );
};

export default Login;
