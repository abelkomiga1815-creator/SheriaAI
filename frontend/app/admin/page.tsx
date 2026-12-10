"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/auth";
import Shell from "@/components/shell/Shell";

type Version = { id: number; version_label: string; status: string; is_published: boolean };
type Doc = { id: number; title: string; year: number; status: string; document_type: string; is_active: boolean; source_authority?: string; versions: Version[] };
type Job = { id: number; version_id: number; job_type: string; status: string; error?: string; stats?: any };

const STATUSES = ["CURRENT", "PROPOSED", "HISTORICAL", "SUPERSEDED", "REPEALED"];
const TYPES = ["CONSTITUTION", "ACT", "REGULATION", "GOVERNMENT_NOTICE", "COURT_DECISION", "UNION", "HISTORICAL_DOCUMENT", "ZANZIBAR", "OTHER"];

export default function AdminPage() {
  const user = useRequireUser(true);
  const [docs, setDocs] = useState<Doc[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [review, setReview] = useState<any[]>([]);
  const [preview, setPreview] = useState<any>(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    setDocs(await api<Doc[]>("/api/admin/documents"));
    setJobs(await api<Job[]>("/api/admin/ingestion-jobs?limit=15"));
  };
  useEffect(() => { if (user) refresh().catch((e) => setMsg(e.message)); }, [user]);
  useEffect(() => {
    if (!jobs.some((j) => j.status === "pending" || j.status === "running")) return;
    const t = setTimeout(() => refresh().catch(() => {}), 3000);
    return () => clearTimeout(t);
  }, [jobs]);

  async function act(fn: () => Promise<any>, ok = "Imekamilika / Done") {
    setMsg(""); setBusy(true);
    try { await fn(); setMsg(ok); await refresh(); } catch (e: any) { setMsg(e.message); } finally { setBusy(false); }
  }

  async function upload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    if (!form.get("effective_from")) form.delete("effective_from");
    form.set("publish", form.get("publish") ? "true" : "false");
    const el = e.currentTarget;
    await act(async () => { await api("/api/admin/documents", { form }); el.reset(); }, "Imepakiwa; inachakatwa / Uploaded; processing");
  }

  async function showPreview(versionId: number) {
    setPreview(await api(`/api/admin/versions/${versionId}/preview?limit=400`));
  }
  async function loadReview() { setReview(await api("/api/admin/review/messages")); }

  if (!user) return null;
  const f = "input mt-1";
  return (
    <Shell title="Usimamizi / Admin">
      <div className="space-y-8">
      <h1 className="font-serif text-3xl font-semibold">Usimamizi / Admin</h1>
      {msg && <p role="status" className="rounded-md border border-line bg-paper p-2 text-sm">{msg}</p>}

      <section>
        <h2 className="mb-2 text-lg font-semibold">Pakia hati / Upload document</h2>
        <form onSubmit={upload} className="grid gap-3 rounded-lg border border-line bg-paper p-4 md:grid-cols-3">
          <label className="text-sm md:col-span-2">Kichwa / Title *<input name="title" required className={f} /></label>
          <label className="text-sm">Mwaka / Year *<input name="year" type="number" required min={1800} max={2100} className={f} /></label>
          <label className="text-sm">Hadhi / Status *<select name="status" className={f} defaultValue="CURRENT">{STATUSES.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label className="text-sm">Aina / Type *<select name="document_type" className={f}>{TYPES.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label className="text-sm">Mamlaka / Jurisdiction *<select name="jurisdiction" className={f}><option>TANZANIA</option><option>ZANZIBAR</option></select></label>
          <label className="text-sm">Lugha / Language<select name="language" className={f}><option>EN</option><option>SW</option><option>MIXED</option></select></label>
          <label className="text-sm">Eneo la sheria / Domain<input name="domain" className={f} placeholder="constitutional, union, labour..." /></label>
          <label className="text-sm">Jina fupi / Short name<input name="short_name" className={f} /></label>
          <label className="text-sm md:col-span-2">Mamlaka ya chanzo / Source authority (inahitajika kuchapisha)<input name="source_authority" className={f} /></label>
          <label className="text-sm">Kiungo cha chanzo / Source URL<input name="source_url" type="url" className={f} /></label>
          <label className="text-sm">Toleo / Version label<input name="version_label" defaultValue="v1" className={f} /></label>
          <label className="text-sm">Inaanza kutumika / Effective from<input name="effective_from" type="date" className={f} /></label>
          <label className="text-sm">Faili / File (PDF, TXT) *<input name="file" type="file" accept=".pdf,.txt,.md" required className={f} /></label>
          <label className="flex items-center gap-2 text-sm md:col-span-2"><input type="checkbox" name="publish" /> Chapisha ikipita ukaguzi / Publish automatically if the quality check passes</label>
          <div className="flex items-end"><button className="btn-primary" disabled={busy}>Pakia / Upload</button></div>
        </form>
      </section>

      <section>
        <h2 className="mb-2 text-lg font-semibold">Nyaraka / Documents</h2>
        <div className="space-y-3">
          {docs.map((d) => (
            <div key={d.id} className="rounded-lg border border-line bg-paper p-3">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-serif text-lg font-semibold">{d.title}</span>
                <span className="text-sm text-muted">{d.year} - {d.document_type}{d.is_active ? "" : " - IMEZIMWA / DISABLED"}</span>
                <select className="input ml-auto w-auto" value={d.status} aria-label="Status"
                  onChange={(e) => act(() => api(`/api/admin/documents/${d.id}`, { method: "PATCH", body: { status: e.target.value } }))}>
                  {STATUSES.map((s) => <option key={s}>{s}</option>)}
                </select>
                <button className="btn-quiet" onClick={() => act(() => api(`/api/admin/documents/${d.id}/${d.is_active ? "disable" : "enable"}`, { method: "POST" }))}>
                  {d.is_active ? "Zima / Disable" : "Washa / Enable"}
                </button>
                <button className="btn-quiet" onClick={() => act(() => api("/api/admin/reindex", { body: { document_ids: [d.id] } }), "Reindex imeanza / Reindex started")}>Reindex</button>
              </div>
              <ul className="mt-2 space-y-1 text-sm">
                {d.versions.map((v) => (
                  <li key={v.id} className="flex flex-wrap items-center gap-2">
                    <span>Toleo / Version <b>{v.version_label}</b> - {v.status} - {v.is_published ? "imechapishwa / published" : "haijachapishwa / draft"}</span>
                    <button className="btn-quiet" onClick={() => showPreview(v.id)}>Hakiki muundo / Preview</button>
                    {v.is_published
                      ? <button className="btn-quiet" onClick={() => act(() => api(`/api/admin/versions/${v.id}/unpublish`, { method: "POST" }))}>Ondoa / Unpublish</button>
                      : <button className="btn-primary" onClick={() => act(() => api(`/api/admin/versions/${v.id}/publish`, { method: "POST" }))}>Chapisha / Publish</button>}
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {docs.length === 0 && <p className="text-muted">Hakuna nyaraka / No documents yet.</p>}
        </div>
      </section>

      {preview && (
        <section>
          <h2 className="mb-2 text-lg font-semibold">Muundo uliotolewa / Extracted structure (toleo {preview.version.label})</h2>
          {preview.last_job?.stats && <pre className="mb-2 overflow-x-auto rounded bg-paper p-2 text-xs">{JSON.stringify(preview.last_job.stats, null, 2)}</pre>}
          <div className="max-h-96 overflow-y-auto rounded-lg border border-line bg-paper">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-chalk"><tr><th className="p-2 text-left">Ibara/Kifungu</th><th className="p-2 text-left">Kichwa</th><th className="p-2 text-left">Herufi</th><th className="p-2 text-left">Maandishi</th></tr></thead>
              <tbody>
                {preview.provisions.map((p: any) => (
                  <tr key={p.id} className="border-t border-line align-top">
                    <td className="p-2 font-semibold">{p.reference}</td><td className="p-2">{p.heading}</td><td className="p-2">{p.chars}</td><td className="p-2 text-muted">{p.text_preview}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section>
        <h2 className="mb-2 text-lg font-semibold">Kazi za uingizaji / Ingestion jobs</h2>
        <table className="w-full rounded-lg border border-line bg-paper text-sm">
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id} className="border-t border-line align-top">
                <td className="p-2">#{j.id}</td><td className="p-2">{j.job_type}</td><td className="p-2 font-semibold">{j.status}</td>
                <td className="p-2 text-muted">{j.error ? <span className="text-red-700">{j.error}</span> : j.stats ? `provisions ${j.stats.provisions}, chunks ${j.stats.chunks}${j.stats.published ? ", published" : ""}${j.stats.structure_warning ? ", ONYO: muundo hafikiwi / structure not detected" : ""}` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section>
        <div className="mb-2 flex items-center gap-3">
          <h2 className="text-lg font-semibold">Majibu ya kupitia / Answers to review</h2>
          <button className="btn-quiet" onClick={loadReview}>Pakia / Load</button>
        </div>
        <ul className="space-y-2">
          {review.map((r) => (
            <li key={r.message_id} className="rounded-lg border border-line bg-paper p-3 text-sm">
              <p className="font-semibold">{r.question}</p>
              <p className="mt-1 whitespace-pre-wrap text-muted">{r.answer.slice(0, 500)}</p>
              <p className="mt-1 text-xs">mode: {r.mode} - low_confidence: {String(r.low_confidence)} - feedback: {r.feedback.map((x: any) => x.rating).join(", ") || "-"}</p>
            </li>
          ))}
        </ul>
      </section>
    </div>
    </Shell>
  );
}
