import React, { createContext, useState, useEffect } from 'react';
import {
  getCurrentSession,
  registerDemo,
  signIn,
  signOut,
  updateCurrentProfile,
} from '../services/authService';

export const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    getCurrentSession()
      .then((sessionUser) => {
        if (active) setUser(sessionUser);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = async (email, password) => {
    const result = await signIn(email, password);
    if (result.success) setUser(result.user);
    return result;
  };

  const register = async (name, email) => {
    const result = await registerDemo(name, email);
    if (result.success) setUser(result.user);
    return result;
  };

  const logout = async () => {
    await signOut();
    setUser(null);
  };

  const updateProfile = async ({ name, email }) => {
    const result = await updateCurrentProfile(name, email);
    if (result.success) setUser(result.user);
    return result;
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, updateProfile }}>
      {children}
    </AuthContext.Provider>
  );
};
