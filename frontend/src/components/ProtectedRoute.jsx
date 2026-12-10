import React, { useContext } from "react";
import { Navigate, Outlet } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { hasRole, roles } from "../services/authorizationService";

const ProtectedRoute = ({
  allowedRoles = roles,
  requireAuthorization = true,
}) => {
  const { user, loading, authorization, accessStatus } =
    useContext(AuthContext);

  if (loading || (user && requireAuthorization && accessStatus === "loading")) {
    return (
      <div className="min-h-screen bg-[#0D101B] flex items-center justify-center">
        <div className="w-10 h-10 border-4 border-[#303D52] border-t-[#60A5FA] rounded-full animate-spin"></div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login?reason=session_expired" replace />;
  }

  const userRole = (user?.role || "").toLowerCase();
  const authorized =
    hasRole(authorization, allowedRoles) ||
    (Boolean(userRole) && (
      allowedRoles.includes(userRole) ||
      ((userRole === "admin" || userRole === "university_admin") && (allowedRoles.includes("university_admin") || allowedRoles.includes("admin")))
    ));

  if (requireAuthorization && !authorized) {
    return <Navigate to="/app/access" replace />;
  }

  return <Outlet />;
};

export default ProtectedRoute;
