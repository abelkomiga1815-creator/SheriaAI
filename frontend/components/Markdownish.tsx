"use client";
import { Fragment, ReactNode } from "react";

/** Minimal renderer for the answer text: paragraphs, "- " lists, pipe tables and [S#] citation tags. */
export function withCitations(text: string, onCite?: (n: number) => void): ReactNode[] {
  return text.split(/(\[S\d+\])/g).map((part, i) => {
    const m = part.match(/^\[S(\d+)\]$/);
    if (!m) return <Fragment key={i}>{part}</Fragment>;
    const n = Number(m[1]);
    return (
      <button
        key={i}
        type="button"
        onClick={() => onCite?.(n)}
        className="mx-0.5 align-super rounded bg-navy/10 px-1 text-[11px] font-semibold text-navy hover:bg-navy/20"
        aria-label={`Chanzo / Source ${n}`}
      >
        {n}
      </button>
    );
  });
}

export default function Markdownish({ text, onCite }: { text: string; onCite?: (n: number) => void }) {
  const lines = text.split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (line.trim().startsWith("|")) {
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        const cells = lines[i].trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) rows.push(cells);
        i++;
      }
      blocks.push(
        <div key={`t${i}`} className="mb-3 overflow-x-auto">
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr>{rows[0]?.map((c, k) => <th key={k} className="border border-line bg-chalk p-2 text-left font-semibold">{c}</th>)}</tr>
            </thead>
            <tbody>
              {rows.slice(1).map((r, a) => (
                <tr key={a}>{r.map((c, k) => <td key={k} className="border border-line p-2 align-top">{withCitations(c, onCite)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    } else if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) items.push(lines[i++].replace(/^\s*[-*]\s+/, ""));
      blocks.push(<ul key={`u${i}`}>{items.map((it, k) => <li key={k}>{withCitations(it, onCite)}</li>)}</ul>);
    } else if (line.trim() === "") {
      i++;
    } else {
      const para: string[] = [];
      while (i < lines.length && lines[i].trim() !== "" && !lines[i].trim().startsWith("|") && !/^\s*[-*]\s+/.test(lines[i])) para.push(lines[i++]);
      blocks.push(<p key={`p${i}`}>{withCitations(para.join(" "), onCite)}</p>);
    }
  }
  return <div className="prose-legal">{blocks}</div>;
}
