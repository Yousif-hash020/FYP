import React, { useContext } from "react";
import { Building2, LogIn, ShieldCheck, Terminal } from "lucide-react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";

const Register = () => {
  const { login } = useContext(AuthContext);

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-[#0D101B] text-[#F1F5F9] relative overflow-hidden p-4">
      <div className="w-full max-w-md p-6 sm:p-8 rounded-xl border border-[#303D52] bg-[#151D2E] shadow-2xl relative z-10">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-xl bg-[#202C42] border border-[#303D52] mb-3">
            <Terminal className="w-6 h-6 text-[#60A5FA]" />
          </div>
          <h1 className="text-[28px] font-bold text-[#F1F5F9] tracking-tight">
            Neuro<span className="text-[#60A5FA]">Proctor</span>
          </h1>
          <p className="text-[13px] text-[#B8C4D6] mt-1">
            Institutional Access Provisioning
          </p>
        </div>

        <div className="bg-[#101625] border border-[#303D52] rounded-xl p-5">
          <Building2 className="w-6 h-6 text-[#60A5FA] mb-3" />
          <h2 className="text-[15px] font-semibold text-[#F1F5F9]">
            Managed by your university
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-[#B8C4D6]">
            Self-registration and role selection are disabled. Contact your
            university exam office if your institutional account has not been
            provisioned.
          </p>
        </div>

        <button
          type="button"
          onClick={() => login("/app/dashboard")}
          className="mt-5 w-full min-h-11 py-2.5 px-4 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-[#F1F5F9] text-sm font-semibold transition-colors flex items-center justify-center gap-2.5"
        >
          <LogIn className="w-4 h-4" />
          Continue with University SSO
        </button>

        <div className="mt-5 flex justify-center">
          <Link
            to="/login"
            className="text-[13px] text-[#60A5FA] hover:text-[#93C5FD] transition-colors font-medium"
          >
            Return to login
          </Link>
        </div>

        <div className="mt-6 text-center border-t border-[#303D52] pt-4 flex items-center justify-center gap-2">
          <ShieldCheck className="w-4 h-4 text-[#34D399]" />
          <p className="text-xs text-[#94A3B8]">
            Managed identity verification — no local passwords stored
          </p>
        </div>
      </div>
    </div>
  );
};

export default Register;
