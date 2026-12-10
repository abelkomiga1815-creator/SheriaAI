"use client";
import { useEffect, useState } from "react";
import Markdownish from "@/components/Markdownish";
import SourceCard, { Source } from "@/components/SourceCard";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/auth";
import Shell from "@/components/shell/Shell";

type Doc = { id: number; title: string; year: number; status: string };

export default function ComparePage() {
  const user = useRequireUser();
  const [docs, setDocs] = useState<Doc[]>([]);
  const [a, setA] = useState<number | "">("");
  const [b, setB] = useState<number | "">("");
  const [topic, setTopic] = useState("");
  const [lang, setLang] = useState("sw");
  const [res, setRes] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    api<Doc[]>("/api/laws").then(setDocs).catch(() => {});
    api<any>("/api/compare/defaults").then((d) => {
      if (d.document_a) setA(d.document_a.id);
      if (d.document_b) setB(d.document_b.id);
    }).catch(() => {});
  }, [user]);

  async function run(e: React.FormEvent) {
    e.preventDefault();
    if (!a || !b) return;
    setBusy(true); setError(""); setRes(null);
    try {
      setRes(await api("/api/compare", { body: { document_a_id: a, document_b_id: b, topic, language: lang } }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const opt = (d: Doc) => <option key={d.id} value={d.id}>{d.title} ({d.year}, {d.status})</option>;
  if (!user) return null;
  return (
    <Shell title="Linganisha sheria / Compare laws">
      <div>
      <h1 className="mb-1 font-serif text-3xl font-semibold">Linganisha sheria / Compare laws</h1>
      <p className="mb-4 text-muted">Kila upande unatoka kwenye hati yake pekee; hadhi ya kila hati inaonyeshwa.</p>
      <form onSubmit={run} className="mb-6 grid gap-3 md:grid-cols-2">
        <label className="text-sm">Hati A / Document A
          <select className="input mt-1" value={a} onChange={(e) => setA(Number(e.target.value))}>{<option value="">-</option>}{docs.map(opt)}</select>
        </label>
        <label className="text-sm">Hati B / Document B
          <select className="input mt-1" value={b} onChange={(e) => setB(Number(e.target.value))}>{<option value="">-</option>}{docs.map(opt)}</select>
        </label>
        <label className="text-sm md:col-span-2">Mada / Topic
          <input className="input mt-1" required minLength={2} value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="mf. Mamlaka ya Rais / e.g. Powers of the President" />
        </label>
        <label className="text-sm">Lugha / Language
          <select className="input mt-1" value={lang} onChange={(e) => setLang(e.target.value)}><option value="sw">Kiswahili</option><option value="en">English</option></select>
        </label>
        <div className="flex items-end"><button className="btn-primary" disabled={busy || !a || !b}>Linganisha / Compare</button></div>
      </form>
      {error && <p role="alert" className="mb-4 text-sm text-red-700">{error}</p>}
      {res && (
        <div className="space-y-6">
          <div className="rounded-lg border border-line bg-paper p-4 font-serif text-[17px]"><Markdownish text={res.answer} /></div>
          {res.sides && (
            <div className="grid gap-4 md:grid-cols-2">
              {(["A", "B"] as const).map((k) => (
                <div key={k}>
                  <h2 className="mb-2 font-sans text-sm font-bold text-navy">
                    {res.sides[k].document.title} ({res.sides[k].document.year}) - {res.sides[k].document.status}
                  </h2>
                  <div className="space-y-2">
                    {res.sides[k].provisions.length === 0 && <p className="text-sm text-muted">Hakuna kifungu kilichopatikana / No provision found.</p>}
                    {res.sides[k].provisions.map((s: Source) => <SourceCard key={s.provision_id} s={s} />)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
    </Shell>
  );
}
