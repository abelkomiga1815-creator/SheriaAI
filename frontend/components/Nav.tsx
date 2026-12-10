"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { clearTokens, storedUser, User } from "@/lib/api";

export default function Nav() {
  const [user, setUser] = useState<User | null>(null);
  const router = useRouter();
  useEffect(() => setUser(storedUser()), []);
  const link = "px-3 py-1.5 rounded-md text-sm hover:bg-white/10";
  return (
    <header className="bg-ink text-white">
      <div className="mx-auto flex max-w-6xl items-center gap-2 px-4 py-3">
        <Link href="/" className="mr-4 font-serif text-lg font-semibold">SheriaAI Tanzania</Link>
        {user && (
          <nav className="flex flex-1 flex-wrap items-center gap-1">
            <Link className={link} href="/">Uliza / Ask</Link>
            <Link className={link} href="/compare">Linganisha / Compare</Link>
            <Link className={link} href="/laws">Sheria / Laws</Link>
            {user.role === "admin" && <Link className={link} href="/admin">Admin</Link>}
          </nav>
        )}
        {user ? (
          <button
            className={link}
            onClick={() => {
              clearTokens();
              router.push("/login");
            }}
          >
            Toka / Sign out
          </button>
        ) : (
          <span className="flex-1" />
        )}
      </div>
    </header>
  );
}
