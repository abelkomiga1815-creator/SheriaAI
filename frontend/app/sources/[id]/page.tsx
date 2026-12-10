"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useRequireUser } from "@/lib/auth";
import Shell from "@/components/shell/Shell";

export default function SourcePage({ params }: { params: { id: string } }) {
  const user = useRequireUser();
  const [s, setS] = useState<any>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (user) api(`/api/sources/${params.id}`).then(setS).catch((e) => setError(e.message));
  }, [user, params.id]);
  if (error) return <p role="alert" className="text-red-700">{error}</p>;
  if (!s) return null;
  const d = s.document, v = s.version;
  return (
    <Shell title={s.reference + (s.heading ? `: ${s.heading}` : "")}>
      <article className="mx-auto max-w-3xl">
      <p className="text-sm text-muted">{d.title} ({d.year}) - {d.status} - {d.jurisdiction}</p>
      <h1 className="mb-1 font-serif text-3xl font-semibold">{s.reference}{s.heading ? `: ${s.heading}` : ""}</h1>
      <p className="mb-4 text-sm text-muted">
        {s.part && <>{s.part}. </>}{s.chapter && <>{s.chapter}. </>}
        Toleo / Version {v.label} ({v.status}){v.effective_from ? `, ${v.effective_from}` : ""}{s.page ? `, uk. / p. ${s.page}` : ""}
      </p>
      {d.status !== "CURRENT" && (
        <p className="mb-4 rounded-md border border-proposed p-2 text-sm text-proposed">
          Hati hii si sheria inayotumika sasa ({d.status}). / This document is not the law currently in force ({d.status}).
        </p>
      )}
      <div className="whitespace-pre-wrap rounded-lg border border-line bg-paper p-5 font-serif text-[17px] leading-8">{s.text}</div>
      <p className="mt-3 text-sm text-muted">Chanzo / Source: {d.source_authority || "-"} {d.source_url && <a className="underline" href={d.source_url} target="_blank" rel="noreferrer">{d.source_url}</a>}</p>
      <div className="mt-4 flex gap-3">
        {s.previous_id && <Link className="btn-quiet" href={`/sources/${s.previous_id}`}>Iliyotangulia / Previous</Link>}
        {s.next_id && <Link className="btn-quiet" href={`/sources/${s.next_id}`}>Inayofuata / Next</Link>}
      </div>
    </article>
    </Shell>
  );
}
