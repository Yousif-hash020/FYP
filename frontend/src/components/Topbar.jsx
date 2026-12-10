import React, { useContext } from "react";
import { Menu, User as UserIcon } from "lucide-react";
import { AuthContext } from "../context/AuthContext";

const Topbar = ({ sidebarOpen, setSidebarOpen }) => {
  const { user, authorization, accessStatus } = useContext(AuthContext);
  const accessLabel =
    {
      loading: "CHECKING ACCESS",
      ready: "ACCESS CONTEXT READY",
      not_provisioned: "IDENTITY SIGNED IN",
      unavailable: "ACCESS UNAVAILABLE",
      disabled: "ACCESS DISABLED",
    }[accessStatus] || "IDENTITY SIGNED IN";
  const assignedRoles = [
    ...new Set(
      authorization?.assignments.map((assignment) => assignment.role) ?? [],
    ),
  ].join(" / ");

  return (
    <header className="sticky top-0 z-40 flex items-center justify-between h-16 px-4 sm:px-6 border-b border-[#303D52] rounded-none bg-[#101625]/95 backdrop-blur-sm">
      <div className="flex items-center gap-4">
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          aria-label={sidebarOpen ? "Collapse navigation" : "Expand navigation"}
          aria-controls="primary-navigation"
          aria-expanded={sidebarOpen}
          className="inline-flex items-center justify-center w-10 h-10 rounded-lg text-[#B8C4D6] border border-transparent hover:border-[#303D52] hover:bg-[#202C42] hover:text-[#F1F5F9] transition-colors"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="hidden md:flex items-center gap-2.5 px-3 py-1 rounded-full bg-[#151D2E] border border-[#303D52]">
          <span
            className={`w-2 h-2 rounded-full ${
              accessStatus === "ready"
                ? "bg-[#34D399]"
                : accessStatus === "disabled" || accessStatus === "unavailable"
                  ? "bg-[#F87171]"
                  : "bg-[#60A5FA]"
            }`}
          />
          <span className="text-xs font-semibold text-[#B8C4D6]">
            {accessLabel}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-4">
        <div className="flex items-center pl-4 border-l border-[#303D52] gap-3">
          <div className="hidden sm:block text-right">
            <p className="text-sm font-semibold text-[#F1F5F9] leading-tight">
              {user?.name || "Operator"}
            </p>
            <p className="text-xs text-[#94A3B8] capitalize mt-0.5">
              {assignedRoles || "Identity only"}
            </p>
          </div>
          <div className="flex items-center justify-center w-10 h-10 rounded-lg border border-[#303D52] bg-[#151D2E] hover:bg-[#202C42] transition-colors">
            <UserIcon className="w-5 h-5 text-[#B8C4D6]" />
          </div>
        </div>
      </div>
    </header>
  );
};

export default Topbar;
