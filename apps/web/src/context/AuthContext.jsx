import React, { createContext, useState, useEffect, useCallback } from "react";
import { getAuthorization } from "../services/authorizationService";
import {
  beginSignIn,
  getCurrentSession,
  loginWithCredentials,
  signOut,
} from "../services/authService";

export const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState(false);
  const [authorization, setAuthorization] = useState(null);
  const [accessStatus, setAccessStatus] = useState("loading");

  const refreshAuthorization = useCallback(async () => {
    const state = await getAuthorization();
    setAuthorization(state.context);
    setAccessStatus(state.status);
    if (state.status === "unauthenticated") setUser(null);
  }, []);

  useEffect(() => {
    if (!user) {
      setAuthorization(null);
      return;
    }
    let active = true;
    setAccessStatus("loading");
    const refresh = async () => {
      const state = await getAuthorization();
      if (!active) return;
      setAuthorization(state.context);
      setAccessStatus(state.status);
      if (state.status === "unauthenticated") setUser(null);
    };
    refresh();
    const interval = setInterval(refresh, 15000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, [user]);

  useEffect(() => {
    let active = true;
    getCurrentSession()
      .then((sessionUser) => {
        if (active) setUser(sessionUser);
      })
      .catch(() => {
        if (active) setSessionError(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!user) return;
    let active = true;
    const expiry = setTimeout(
      () => {
        if (active) setUser(null);
      },
      Math.max(0, user.expiresAt * 1000 - Date.now()),
    );
    const check = setInterval(() => {
      getCurrentSession()
        .then((sessionUser) => {
          if (active && sessionUser === null) setUser(null);
        })
        .catch(() => {
          if (active) setSessionError(true);
        });
    }, 30000);
    return () => {
      active = false;
      clearInterval(expiry);
      clearInterval(check);
    };
  }, [user]);

  const login = (returnTo = "/app/dashboard") => {
    beginSignIn(returnTo);
  };

  const loginWithPassword = async (email, password) => {
    const sessionUser = await loginWithCredentials(email, password);
    setUser(sessionUser);
    const state = await getAuthorization();
    setAuthorization(state.context);
    setAccessStatus(state.status);
    return sessionUser;
  };

  const logout = async () => {
    await signOut();
    setUser(null);
    setAuthorization(null);
    setAccessStatus("unauthenticated");
  };

  const userRole = (user?.role || "").toLowerCase();
  const isAdmin =
    userRole === "university_admin" ||
    userRole === "exam_admin" ||
    userRole === "admin" ||
    (authorization?.assignments || []).some((a) =>
      ["university_admin", "exam_admin", "admin"].includes(a.role)
    );
  const isInvigilator =
    userRole === "invigilator" ||
    (authorization?.assignments || []).some((a) => a.role === "invigilator");

  return (
    <AuthContext.Provider
      value={{
        user,
        userRole,
        isAdmin,
        isInvigilator,
        loading,
        sessionError,
        login,
        loginWithPassword,
        logout,
        authorization,
        accessStatus,
        refreshAuthorization,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};
