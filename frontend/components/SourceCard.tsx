import Link from "next/link";

export type Source = {
  index: number; tag: string; provision_id: number; document_title: string; year: number; status: string;
  reference: string; heading?: string | null; page?: number | null; version?: string | null;
  source_authority?: string | null; source_url?: string | null; side?: string | null; excerpt: string;
};

const STATUS_STYLE: Record<string, string> = {
  CURRENT: "border-inforce text-inforce bg-inforce/5",
  PROPOSED: "border-proposed text-proposed bg-proposed/5",
  HISTORICAL: "border-historical text-historical bg-historical/5",
  SUPERSEDED: "border-historical text-historical bg-historical/5",
  REPEALED: "border-historical text-historical bg-historical/5",
};
const STATUS_LABEL: Record<string, string> = {
  CURRENT: "In force / Inayotumika",
  PROPOSED: "Proposed / Pendekezo",
  HISTORICAL: "Historical / Historia",
  SUPERSEDED: "Superseded / Imebadilishwa",
  REPEALED: "Repealed / Imefutwa",
};

export default function SourceCard({ s, id }: { s: Source; id?: string }) {
  const style = STATUS_STYLE[s.status] || "border-line text-muted";
  return (
    <article id={id} className={`rounded-xl border border-line border-l-4 bg-surface p-4 ${style.split(" ")[0]}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2 mb-2">
        <div className="flex items-center gap-2">
          <span className="w-5 h-5 rounded bg-navySoft flex items-center justify-center text-[10px] font-bold text-navy">
            [{s.index}]
          </span>
          <h4 className="font-serif text-base font-semibold text-ink">
            {s.document_title} ({s.year})
          </h4>
        </div>
        <span className={`text-xs font-semibold ${style.split(" ")[1]}`}>{STATUS_LABEL[s.status] || s.status}</span>
      </div>
      <p className="mb-2 text-ink text-sm leading-6">
        {s.reference}
        {s.heading && s.heading !== s.reference ? ` - ${s.heading}` : ""}
        {s.page ? `, p. ${s.page}` : ""}
        {s.side ? ` (side ${s.side})` : ""}
      </p>
      <p className="mb-3 font-serif text-muted leading-6">{s.excerpt}</p>
      <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
        {s.source_authority && <span>{s.source_authority}</span>}
        {s.version && <span>Version: {s.version}</span>}
        <Link className="font-semibold text-navy underline hover:text-navyDark" href={`/sources/${s.provision_id}`}>
          Open source
        </Link>
        {s.source_url && (
          <a className="underline text-muted hover:text-ink" href={s.source_url} target="_blank" rel="noreferrer">
            Official link
          </a>
        )}
      </div>
    </article>
  );
}
