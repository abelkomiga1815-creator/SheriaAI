"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/auth";
import Shell from "@/components/shell/Shell";

type Doc = { id: number; title: string; year: number; status: string; document_type: string; jurisdiction: string; source_authority?: string };
type Prov = { id: number; label: string; heading?: string; preview?: string };

export default function LawsPage() {
  const user = useRequireUser();
  const [docs, setDocs] = useState<Doc[]>([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [provs, setProvs] = useState<Prov[]>([]);

  const load = () => api<Doc[]>(`/api/laws?q=${encodeURIComponent(q)}${status ? `&status=${status}` : ""}`).then(setDocs).catch(() => {});
  useEffect(() => { if (user) load(); }, [user, status]);

  async function toggle(id: number) {
    if (open === id) return setOpen(null);
    setOpen(id);
    setProvs(await api<Prov[]>(`/api/laws/${id}/provisions?limit=200`));
  }
  if (!user) return null;
  return (
    <Shell title="Sheria na nyaraka / Laws and documents">
      <div>
      <h1 className="mb-4 font-serif text-3xl font-semibold">Sheria na nyaraka / Laws and documents</h1>
      <form className="mb-4 flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); load(); }}>
        <input className="input max-w-xs" placeholder="Tafuta / Search" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="input w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Hadhi zote / All statuses</option>
          {["CURRENT", "PROPOSED", "HISTORICAL", "SUPERSEDED", "REPEALED"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <button className="btn-quiet">Tafuta</button>
      </form>
      {docs.length === 0 && <p className="text-muted">Hakuna nyaraka bado. Msimamizi anahitaji kuweka nyaraka. / No documents yet; an administrator needs to add them.</p>}
      <ul className="space-y-2">
        {docs.map((d) => (
          <li key={d.id} className="rounded-md border border-line bg-paper p-3">
            <button className="w-full text-left" onClick={() => toggle(d.id)}>
              <span className="font-serif text-lg font-semibold">{d.title}</span>
              <span className="ml-2 text-sm text-muted">{d.year} - {d.status} - {d.document_type} - {d.jurisdiction}</span>
            </button>
            {open === d.id && (
              <ul className="mt-3 max-h-80 space-y-1 overflow-y-auto border-t border-line pt-2 text-sm">
                {provs.map((p) => (
                  <li key={p.id}><Link className="text-navy underline" href={`/sources/${p.id}`}>{p.label}</Link>{p.heading ? ` - ${p.heading}` : ""}</li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </div>
    </Shell>
  );
}
