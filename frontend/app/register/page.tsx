"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, saveTokens } from "@/lib/api";

export default function Page() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const isRegister = "register" === "register";

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const body = isRegister ? { email, password, full_name: fullName || null, language: "sw" } : { email, password };
      const t = await api("/api/auth/register", { body, auth: false });
      saveTokens(t);
      window.location.href = "/";
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-sm">
      <h1 className="mb-4 font-serif text-2xl font-semibold">Fungua akaunti / Create account</h1>
      <form onSubmit={submit} className="space-y-3">
        {isRegister && (
          <label className="block text-sm">Jina / Name
            <input className="input mt-1" value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" />
          </label>
        )}
        <label className="block text-sm">Barua pepe / Email
          <input className="input mt-1" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
        </label>
        <label className="block text-sm">Nenosiri / Password {isRegister && "(angalau herufi 8 / min 8 characters)"}
          <input className="input mt-1" type="password" required minLength={isRegister ? 8 : 1} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={isRegister ? "new-password" : "current-password"} />
        </label>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <button className="btn-primary w-full" disabled={busy}>Fungua akaunti / Create account</button>
      </form>
      <p className="mt-4 text-sm text-muted">
        {isRegister ? <>Tayari una akaunti? <Link className="underline" href="/login">Ingia</Link></> : <>Huna akaunti? <Link className="underline" href="/register">Fungua akaunti</Link></>}
      </p>
    </div>
  );
}
