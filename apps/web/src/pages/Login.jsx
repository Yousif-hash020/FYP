import React, { useContext } from "react";
import { Building2, LogIn, ShieldCheck, Terminal } from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";

const Login = () => {
  const { login, sessionError } = useContext(AuthContext);
  const [searchParams] = useSearchParams();
  const expired = searchParams.get("reason") === "session_expired";

  return (
    <div className="flex flex-col items-center justify-center h-screen bg-black text-white relative overflow-hidden font-inter selection:bg-white selection:text-black p-4">
      <div className="absolute inset-0 w-full h-full pointer-events-none opacity-20">
        <div className="absolute top-[20%] left-[10%] w-[2px] h-[100px] bg-white"></div>
        <div className="absolute top-[20%] left-[10%] w-[100px] h-[2px] bg-white"></div>
        <div className="absolute bottom-[20%] right-[10%] w-[2px] h-[100px] bg-white"></div>
        <div className="absolute bottom-[20%] right-[10%] w-[100px] h-[2px] bg-white"></div>
      </div>

      <div className="w-full max-w-md p-6 md:p-8 glass-panel border-white/20 clip-chamfer relative z-10 bg-black/80 backdrop-blur-xl max-h-full flex flex-col justify-center">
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

        <div className="text-center mb-6 shrink-0">
          <div className="flex justify-center mb-4">
            <Terminal className="w-10 h-10 text-white animate-pulse-slow" />
          </div>
          <h1
            className="text-3xl md:text-4xl font-bold text-white mb-1 tracking-[0.2em] uppercase"
            style={{ fontFamily: "'Bebas Neue', sans-serif" }}
          >
            Neuro<span className="text-white/50">Proctor</span>
          </h1>
          <p className="text-[9px] text-white/50 tracking-[0.4em] uppercase font-mono">
            University Authentication
          </p>
        </div>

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

        <div className="space-y-4">
          <div className="bg-white/5 border border-white/15 clip-chamfer p-4 flex gap-4">
            <Building2 className="w-5 h-5 text-white/70 shrink-0 mt-0.5" />
            <div>
              <p className="text-[10px] tracking-[0.18em] uppercase text-white">
                Institution SSO
              </p>
              <p className="mt-2 text-[9px] leading-5 tracking-wider text-white/45 font-mono">
                Sign in through your university identity provider. NeuroProctor
                never collects your password.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => login("/app/dashboard")}
            className="w-full py-4 px-4 bg-white hover:bg-white/90 text-black text-[10px] md:text-[11px] font-bold tracking-[0.3em] uppercase clip-chamfer shadow-[0_0_15px_rgba(255,255,255,0.2)] hover:shadow-[0_0_25px_rgba(255,255,255,0.4)] transition-all flex items-center justify-center gap-3"
          >
            <LogIn className="w-4 h-4" />
            Continue with University SSO
          </button>
        </div>

        <div className="mt-5 text-center">
          <Link
            to="/register"
            className="text-[8px] text-white/50 tracking-[0.2em] uppercase hover:text-white transition-colors border-b border-transparent hover:border-white pb-0.5"
          >
            Need access?
          </Link>
        </div>

        <div className="mt-6 text-center border-t border-white/10 pt-4 shrink-0 flex items-center justify-center gap-2">
          <ShieldCheck className="w-3 h-3 text-white/30" />
          <p className="text-[7px] md:text-[8px] text-white/30 tracking-[0.3em] uppercase font-mono">
            Secure institutional access
          </p>
        </div>
      </div>
    </div>
  );
};

export default Login;
