"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { storedUser, User } from "./api";

/** Redirects to /login when there is no session; returns the stored user once known. */
export function useRequireUser(adminOnly = false): User | null {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  useEffect(() => {
    const u = storedUser();
    if (!u) router.replace("/login");
    else if (adminOnly && u.role !== "admin") router.replace("/");
    else setUser(u);
  }, [router, adminOnly]);
  return user;
}
