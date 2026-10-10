import React, { createContext, useState, useEffect } from "react";
import {
  beginSignIn,
  getCurrentSession,
  signOut,
} from "../services/authService";

export const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState(false);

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
      clearTimeout(expiry);
      clearInterval(check);
    };
  }, [user]);

  const login = (returnTo = "/app/dashboard") => {
    beginSignIn(returnTo);
  };

  const logout = async () => {
    await signOut();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, sessionError, login, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
};
