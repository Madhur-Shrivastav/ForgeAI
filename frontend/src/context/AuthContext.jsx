import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../services/api";
const C = createContext(null);
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null),
    [loading, setLoading] = useState(true);
  useEffect(() => {
    if (!localStorage.getItem("forgeai_access_token")) {
      setLoading(false);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => {
        localStorage.removeItem("forgeai_access_token");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);
  const login = async (p) => {
    const r = await api.login(p);
    localStorage.setItem("forgeai_access_token", r.access_token);
    setUser(r.user);
    return r.user;
  };
  const register = async (p) => {
    const r = await api.register(p);
    localStorage.setItem("forgeai_access_token", r.access_token);
    setUser(r.user);
    return r.user;
  };
  const logout = () => {
    localStorage.removeItem("forgeai_access_token");
    setUser(null);
  };
  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading],
  );
  return <C.Provider value={value}>{children}</C.Provider>;
}
export const useAuth = () => {
  const v = useContext(C);
  if (!v) throw Error("useAuth must be inside AuthProvider");
  return v;
};
