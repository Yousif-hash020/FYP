import React, { useContext } from "react";
import { Building2, Mail, User, UserCircle2 } from "lucide-react";
import { AuthContext } from "../context/AuthContext";

const Profile = () => {
  const { user } = useContext(AuthContext);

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
          Verified institutional identity claims
        </p>
      </div>

      <div className="glass-panel p-6 border-white/10 space-y-5">
        <div className="flex gap-4 items-center border-b border-white/10 pb-5">
          <Building2 className="w-6 h-6 text-white/50" />
          <p className="text-[10px] leading-5 tracking-wider text-white/50 font-mono">
            Name and email are managed by your university identity provider.
            Passwords are never stored by NeuroProctor.
          </p>
        </div>
        <div>
          <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/50 mb-2">
            Display Name
          </p>
          <div className="bg-black/50 border border-white/20 clip-chamfer py-3 px-4 text-[11px] tracking-widest text-white font-mono flex items-center gap-3">
            <User className="w-4 h-4 text-white/50" />{" "}
            {user?.name || "Unavailable"}
          </div>
        </div>
        <div>
          <p className="text-[10px] font-bold tracking-[0.2em] uppercase text-white/50 mb-2">
            Email
          </p>
          <div className="bg-black/50 border border-white/20 clip-chamfer py-3 px-4 text-[11px] tracking-widest text-white font-mono flex items-center gap-3">
            <Mail className="w-4 h-4 text-white/50" />{" "}
            {user?.email || "Not supplied by identity provider"}
          </div>
        </div>
      </div>
    </div>
  );
};

export default Profile;
