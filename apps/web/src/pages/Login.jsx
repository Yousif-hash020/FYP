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
    <div className="flex flex-col items-center justify-center min-h-screen bg-black text-white relative overflow-hidden font-inter selection:bg-white selection:text-black p-4 py-8">
      {/* Decorative cyber grid accents */}
      <div className="absolute inset-0 w-full h-full pointer-events-none opacity-20">
        <div className="absolute top-[20%] left-[10%] w-[2px] h-[100px] bg-white"></div>
        <div className="absolute top-[20%] left-[10%] w-[100px] h-[2px] bg-white"></div>
        <div className="absolute bottom-[20%] right-[10%] w-[2px] h-[100px] bg-white"></div>
        <div className="absolute bottom-[20%] right-[10%] w-[100px] h-[2px] bg-white"></div>
      </div>

      <div className="w-full max-w-md p-6 md:p-8 glass-panel border-white/20 clip-chamfer relative z-10 bg-black/85 backdrop-blur-xl flex flex-col justify-center my-auto">
        <div className="absolute top-0 right-0 p-4">
          <div
            className="flex gap-1 h-[15px] relative"
            style={{ transform: "skewX(-25deg)" }}
          >
            <div className="w-[3px] bg-white/30"></div>
            <div className="w-[3px] bg-white/30"></div>
            <div className="w-[3px] bg-white/30"></div>
          </div>
        </div>

        {/* Header */}
        <div className="text-center mb-6 shrink-0">
          <div className="flex justify-center mb-3">
            <Terminal className="w-9 h-9 text-white animate-pulse-slow" />
          </div>
          <h1
            className="text-3xl md:text-4xl font-bold text-white mb-1 tracking-[0.2em] uppercase"
            style={{ fontFamily: "'Bebas Neue', sans-serif" }}
          >
            Neuro<span className="text-white/50">Proctor</span>
          </h1>
          <p className="text-[9px] text-white/50 tracking-[0.4em] uppercase font-mono">
            Administrator Authentication
          </p>
        </div>

        {/* Alerts */}
        {(expired || sessionError) && (
          <div
            role="alert"
            className="mb-4 p-3 bg-amber-900/20 border border-amber-500/40 text-amber-100 text-[10px] text-center tracking-wider font-mono clip-chamfer"
          >
            {expired
              ? "Your session expired. Authenticate again to continue."
              : "The identity service is unavailable. Please try again."}
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="mb-4 p-3 bg-red-950/40 border border-red-500/60 text-red-200 text-[10px] tracking-wider font-mono clip-chamfer flex items-start gap-2"
          >
            <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" />
            <div className="flex-1">{errorMessage}</div>
          </div>
        )}

        {/* Admin Login Form */}
        <form onSubmit={handleAdminSubmit} className="space-y-4">
          <div>
            <label className="block text-[9px] uppercase tracking-[0.2em] text-white/70 font-mono mb-1.5">
              Admin Email
            </label>
            <div className="relative">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-white/40">
                <Mail className="w-4 h-4" />
              </div>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="admin@university.edu"
                disabled={submitting}
                className="w-full pl-9 pr-3 py-2.5 bg-white/5 border border-white/20 focus:border-white focus:outline-none text-white text-xs font-mono placeholder:text-white/30 transition-colors"
              />
            </div>
          </div>

          <div>
            <label className="block text-[9px] uppercase tracking-[0.2em] text-white/70 font-mono mb-1.5">
              Password
            </label>
            <div className="relative">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-white/40">
                <Lock className="w-4 h-4" />
              </div>
              <input
                type={showPassword ? "text" : "password"}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                disabled={submitting}
                className="w-full pl-9 pr-10 py-2.5 bg-white/5 border border-white/20 focus:border-white focus:outline-none text-white text-xs font-mono placeholder:text-white/30 transition-colors"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute inset-y-0 right-0 pr-3 flex items-center text-white/40 hover:text-white transition-colors"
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
            className="w-full py-3.5 px-4 bg-white hover:bg-white/90 disabled:bg-white/40 text-black text-[11px] font-bold tracking-[0.25em] uppercase clip-chamfer shadow-[0_0_15px_rgba(255,255,255,0.2)] hover:shadow-[0_0_25px_rgba(255,255,255,0.4)] transition-all flex items-center justify-center gap-2 mt-2"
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
            <div className="w-full border-t border-white/15"></div>
          </div>
          <div className="relative flex justify-center text-[8px] uppercase tracking-[0.3em] font-mono">
            <span className="bg-black/80 px-2 text-white/40">
              Institutional SSO
            </span>
          </div>
        </div>

        {/* SSO Option */}
        <div className="space-y-3">
          <button
            type="button"
            onClick={() => login(returnTo)}
            className="w-full py-3 px-4 bg-white/5 hover:bg-white/10 border border-white/15 text-white text-[10px] font-medium tracking-[0.2em] uppercase clip-chamfer transition-all flex items-center justify-center gap-2"
          >
            <Building2 className="w-4 h-4 text-white/70" />
            Continue with University SSO
          </button>
        </div>

        <div className="mt-5 text-center">
          <Link
            to="/register"
            className="text-[8px] text-white/50 tracking-[0.2em] uppercase hover:text-white transition-colors border-b border-transparent hover:border-white pb-0.5"
          >
            Need institutional access?
          </Link>
        </div>

        <div className="mt-5 text-center border-t border-white/10 pt-3 shrink-0 flex items-center justify-center gap-2">
          <ShieldCheck className="w-3 h-3 text-white/30" />
          <p className="text-[7px] md:text-[8px] text-white/30 tracking-[0.3em] uppercase font-mono">
            Protected by Argon2id & Role-Based Access Governance
          </p>
        </div>
      </div>
    </div>
  );
};

export default Login;
