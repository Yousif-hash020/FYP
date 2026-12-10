import React, { useContext, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  Video,
  FileText,
  Settings,
  LogOut,
  Brain,
  UserCircle2,
  Users,
  Activity,
  Bell,
  Shield,
  HandHelping,
  Sparkles,
} from "lucide-react";
import clsx from "clsx";
import { AuthContext } from "../context/AuthContext";
import { hasRole } from "../services/authorizationService";

const Sidebar = ({ isOpen }) => {
  const { user, logout, authorization } = useContext(AuthContext);
  const navigate = useNavigate();
  const [logoutError, setLogoutError] = useState(false);

  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login");
    } catch {
      setLogoutError(true);
    }
  };

  const userRole = (user?.role || "").toLowerCase();
  const isAdmin =
    hasRole(authorization, ["university_admin", "exam_admin"]) ||
    userRole === "university_admin" ||
    userRole === "exam_admin" ||
    userRole === "admin";
  const _isInvigilator =
    !isAdmin &&
    (hasRole(authorization, ["invigilator"]) || userRole === "invigilator");

  const allNavItems = isAdmin
    ? [
        { name: "Overview", path: "/app/dashboard", icon: LayoutDashboard },
        { name: "Examinations", path: "/app/exams", icon: FileText },
        { name: "Sessions", path: "/app/sessions", icon: Video },
        { name: "Students", path: "/app/admin/students", icon: Users },
        { name: "Invigilators", path: "/app/admin/invigilators", icon: UserCircle2 },
        { name: "Alerts", path: "/app/alerts", icon: Bell },
        { name: "Reports", path: "/app/reports", icon: Activity },
        { name: "Settings", path: "/app/settings", icon: Settings },
        { name: "NeuroProctor AI", path: "/app/assistant", icon: Sparkles },
      ]
    : [
        { name: "Dashboard", path: "/app/dashboard", icon: LayoutDashboard },
        { name: "My Duties", path: "/app/sessions", icon: Video },
        { name: "Live Monitoring", path: "/app/live-monitoring", icon: Activity },
        { name: "Alerts", path: "/app/alerts", icon: Bell },
        { name: "Reports", path: "/app/reports", icon: FileText },
        { name: "NeuroProctor AI", path: "/app/assistant", icon: Sparkles },
      ];

  const navItems = allNavItems;


  return (
    <aside
      className={clsx(
        "border-r border-[#303D52] rounded-none h-screen flex flex-col transition-all duration-300 z-50 bg-[#101625] text-[#F1F5F9] absolute md:relative no-print shrink-0",
        isOpen
          ? "w-68 translate-x-0"
          : "w-68 -translate-x-full md:translate-x-0 md:w-20",
      )}
    >
      <div className="flex items-center justify-center h-16 px-4 border-b border-[#303D52] relative">
        <div className="flex items-center justify-center w-9 h-9 rounded-lg bg-[#202C42] border border-[#303D52] shrink-0">
          <Brain className="w-5 h-5 text-[#60A5FA]" />
        </div>
        {isOpen && (
          <span className="ml-3 text-base font-bold tracking-tight text-[#F1F5F9] whitespace-nowrap">
            Neuro<span className="text-[#60A5FA]">Proctor</span>
          </span>
        )}
      </div>

      <nav id="primary-navigation" aria-label="Primary" className="flex-1 px-3 py-5 space-y-1.5 overflow-y-auto">
        {isOpen && (
          <div className="text-xs font-semibold uppercase tracking-wider text-[#94A3B8] mb-3 px-3">
            Modules
          </div>
        )}

        {navItems.map((item) => (
          <NavLink
            key={item.name}
            to={item.path}
            end={item.path === "/app/dashboard"}
            aria-label={item.name}
            title={isOpen ? undefined : item.name}
            className={({ isActive }) =>
              clsx(
                "flex items-center min-h-11 px-3.5 py-2.5 rounded-lg transition-colors duration-150 group relative",
                !isOpen && "md:justify-center md:px-0",
                isActive
                  ? "bg-[#202C42] text-[#F1F5F9] border-l-2 border-[#60A5FA] font-semibold shadow-sm"
                  : "text-[#B8C4D6] hover:bg-[#202C42]/70 hover:text-[#F1F5F9] font-medium",
              )
            }
          >
            <item.icon className="w-5 h-5 shrink-0" />
            {isOpen && (
              <span className="ml-3.5 text-[14.5px] leading-snug truncate">
                {item.name}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="p-3 border-t border-[#303D52]">
        {logoutError && (
          <p role="alert" className="text-xs text-[#F87171] mb-2 px-2">
            Logout could not be confirmed. Please retry.
          </p>
        )}
        <button
          onClick={handleLogout}
          aria-label="Logout"
          title={isOpen ? undefined : "Logout"}
          className={clsx(
            "flex items-center w-full min-h-11 px-3.5 py-2.5 rounded-lg text-[#B8C4D6] font-medium transition-colors hover:bg-[#F87171]/15 hover:text-[#F87171] group",
            !isOpen && "md:justify-center md:px-0",
          )}
        >
          <LogOut className="w-5 h-5 shrink-0 group-hover:text-[#F87171]" />
          {isOpen && (
            <span className="ml-3.5 text-[14.5px]">
              Logout
            </span>
          )}
        </button>
      </div>
    </aside>
  );
};

export default Sidebar;
