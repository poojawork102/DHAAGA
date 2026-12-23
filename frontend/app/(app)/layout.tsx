"use client";
import AppShell from "@/components/AppShell";
import { useRequireRole } from "@/lib/auth";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const user = useRequireRole();
  if (!user) return null;
  return <AppShell>{children}</AppShell>;
}
