"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { HOME, useAuth } from "@/lib/auth";

export default function Index() {
  const { user, ready } = useAuth();
  const router = useRouter();
  useEffect(() => { if (ready) router.replace(user ? HOME[user.role] : "/login"); }, [ready, user, router]);
  return null;
}
