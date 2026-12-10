import React from 'react';
import bgImg from '../assets/bg_img.png';
import { Terminal, Shield, Eye, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';

export default function Landing() {
  return (
    <div className="relative min-h-screen bg-[#0D101B] text-[#F1F5F9] overflow-y-auto overflow-x-hidden selection:bg-[#2563EB] selection:text-white">
      {/* Background Image */}
      <div className="absolute inset-0 z-0">
        <img src={bgImg} alt="Background" className="w-full h-full object-cover opacity-15" />
        <div className="absolute inset-0 bg-gradient-to-b from-[#0D101B]/85 via-[#0D101B]/70 to-[#0D101B]"></div>
      </div>

      <nav className="relative z-10 flex items-center justify-between px-8 py-5 border-b border-[#303D52] bg-[#101625]/90 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <Terminal className="w-6 h-6 text-[#60A5FA]" />
          <span className="text-xl font-bold tracking-tight text-[#F1F5F9]">
            Neuro<span className="text-[#60A5FA]">Proctor</span>
          </span>
        </div>
        <Link to="/login" className="np-btn np-btn-primary">
          System Login
        </Link>
      </nav>

      <main className="relative z-10 flex flex-col items-center justify-center min-h-[calc(100vh-80px)] px-4 py-12 text-center">
        <div className="np-badge np-badge-info mb-6">
          <span className="w-2 h-2 bg-[#60A5FA] rounded-full animate-pulse"></span>
          <span>Human-Reviewed Institutional Proctoring</span>
        </div>
        
        <h1 className="text-4xl sm:text-6xl font-bold tracking-tight text-[#F1F5F9] mb-5 max-w-4xl">
          Uncompromised Examination <span className="text-[#60A5FA]">Integrity</span>
        </h1>
        
        <p className="max-w-2xl text-[15px] sm:text-[16px] text-[#B8C4D6] leading-relaxed mb-10">
          Privacy-conscious exam monitoring with transparent machine observations presented exclusively for authorized human review. No automated misconduct verdicts.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 max-w-4xl w-full text-left">
          {[
            { title: "Object Observation", desc: "Real-time telemetry flags secondary devices for invigilator review.", icon: Eye },
            { title: "Identity Review", desc: "Institutional enrollment matching with audit trail accountability.", icon: Shield },
            { title: "Review Support", desc: "Decision-support assistance with zero automated disciplinary decisions.", icon: ShieldAlert }
          ].map((feature, idx) => (
            <div key={idx} className="np-card p-6 hover:border-[#60A5FA]/50 transition-all">
              <feature.icon className="w-7 h-7 mb-3.5 text-[#60A5FA]" />
              <h3 className="text-[16px] font-semibold text-[#F1F5F9] mb-2">{feature.title}</h3>
              <p className="text-[14px] text-[#B8C4D6] leading-relaxed">{feature.desc}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
