"use client";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { api, getSession, setSession } from "./api";
import type { Role, User } from "./types";

interface AuthCtx { user: User | null; ready: boolean; signIn: (id: string, pw: string) => Promise<User>; signOut: () => void }
const Ctx = createContext<AuthCtx>({ user: null, ready: false, signIn: async () => { throw new Error() }, signOut: () => {} });

export const HOME: Record<Role, string> = { owner: "/owner", ca: "/ca", officer: "/officer", dic: "/cluster" };

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => { setUser(getSession()?.user ?? null); setReady(true); }, []);
  async function signIn(user_id: string, password: string) {
    const r = await api<{ token: string; user: User; expires_in: number }>("/auth/login",
      { method: "POST", body: { user_id, password }, auth: false });
    setSession({ token: r.token, user: r.user, expires_at: Date.now() + r.expires_in * 1000 });
    setUser(r.user);
    return r.user;
  }
  function signOut() { setSession(null); setUser(null); }
  return <Ctx.Provider value={{ user, ready, signIn, signOut }}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);

/* Pages call this: redirects to /login when signed out, or home when the role isn't allowed. */
export function useRequireRole(roles?: Role[]) {
  const { user, ready } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!ready) return;
    if (!user) router.replace("/login");
    else if (roles && !roles.includes(user.role)) router.replace(HOME[user.role]);
  }, [ready, user, roles, router]);
  return user && (!roles || roles.includes(user.role)) ? user : null;
}
