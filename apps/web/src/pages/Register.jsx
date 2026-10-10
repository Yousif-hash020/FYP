import React, { useContext } from "react";
import { Building2, LogIn, ShieldCheck, Terminal } from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";

const Register = () => {
  const { login } = useContext(AuthContext);

  return (
    <div className="flex flex-col items-center justify-center h-screen bg-black text-white relative overflow-hidden font-inter selection:bg-white selection:text-black p-4">
      <div className="absolute inset-0 w-full h-full pointer-events-none opacity-20">
        <div className="absolute top-[20%] left-[10%] w-[2px] h-[100px] bg-white"></div>
        <div className="absolute top-[20%] left-[10%] w-[100px] h-[2px] bg-white"></div>
        <div className="absolute bottom-[20%] right-[10%] w-[2px] h-[100px] bg-white"></div>
        <div className="absolute bottom-[20%] right-[10%] w-[100px] h-[2px] bg-white"></div>
      </div>

      <div className="w-full max-w-md p-8 glass-panel border-white/20 clip-chamfer relative z-10 bg-black/80 backdrop-blur-xl">
        <div className="text-center mb-6">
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
            Access Provisioning
          </p>
        </div>

        <div className="bg-white/5 border border-white/15 clip-chamfer p-5">
          <Building2 className="w-6 h-6 text-white/70 mb-4" />
          <h2 className="text-xs uppercase tracking-[0.2em] text-white">
            Managed by your university
          </h2>
          <p className="mt-3 text-[9px] leading-5 tracking-wider text-white/50 font-mono">
            Self-registration and role selection are disabled. Contact your
            university exam office if your institutional account has not been
            provisioned.
          </p>
        </div>

        <button
          type="button"
          onClick={() => login("/app/dashboard")}
          className="mt-5 w-full py-4 px-4 bg-white hover:bg-white/90 text-black text-[10px] font-bold tracking-[0.3em] uppercase clip-chamfer transition-all flex items-center justify-center gap-3"
        >
          <LogIn className="w-4 h-4" />
          Continue with University SSO
        </button>

        <div className="mt-5 flex justify-center">
          <Link
            to="/login"
            className="text-[8px] text-white/50 tracking-[0.2em] uppercase hover:text-white transition-colors border-b border-transparent hover:border-white pb-0.5"
          >
            Return to login
          </Link>
        </div>

        <div className="mt-6 text-center border-t border-white/10 pt-4 flex items-center justify-center gap-2">
          <ShieldCheck className="w-3 h-3 text-white/30" />
          <p className="text-[8px] text-white/30 tracking-[0.3em] uppercase font-mono">
            No local passwords
          </p>
        </div>
      </div>
    </div>
  );
};

export default Register;
