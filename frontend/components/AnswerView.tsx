"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import Markdownish from "./Markdownish";
import SourceCard, { Source } from "./SourceCard";

export type ChatResult = {
  message_id: number; answer: string; sections: Record<string, string>; sources: Source[]; mode: string; language: string;
  high_risk: boolean; low_confidence: boolean; insufficient_evidence: boolean; clarification_needed: boolean;
  validation: { passed: boolean; issues: { code: string; severity: string; message: string }[] };
};

const T = {
  sw: { answer: "Jibu", simple: "Kwa lugha rahisi", comparison: "Linganisho", basis: "Msingi wa kisheria", source: "Chanzo", important: "Muhimu", copy: "Nakili", copied: "Imenakiliwa", helpful: "Inasaidia", notHelpful: "Haisaidii", thanks: "Asante" },
  en: { answer: "Answer", simple: "In simple terms", comparison: "Comparison", basis: "Legal basis", source: "Source", important: "Important", copy: "Copy", copied: "Copied", helpful: "Helpful", notHelpful: "Not helpful", thanks: "Thanks" },
};

export default function AnswerView({ r, withFeedback = true }: { r: ChatResult; withFeedback?: boolean }) {
  const t = T[r.language === "en" ? "en" : "sw"];
  const [copied, setCopied] = useState(false);
  const [rated, setRated] = useState(false);
  const cite = (n: number) => document.getElementById(`src-${r.message_id}-${n}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  const sec = r.sections || {};

  const block = (key: string, title: string, body?: string) =>
    body ? (
      <section className="mb-5">
        <h3 className="mb-2 font-sans text-xs font-bold tracking-wider text-navy uppercase">{title}</h3>
        <div className="font-serif text-[16.5px] leading-7 text-ink"><Markdownish text={body} onCite={cite} /></div>
      </section>
    ) : null;

  async function rate(v: 1 | -1) {
    try {
      await api("/api/feedback", { body: { message_id: r.message_id, rating: v } });
      setRated(true);
    } catch {}
  }

  return (
    <div className="rounded-xl border border-line bg-surface p-5 shadow-soft">
      {r.clarification_needed || r.insufficient_evidence ? (
        <div className="font-serif text-[16.5px] leading-7 text-ink"><Markdownish text={r.answer} /></div>
      ) : (
        <>
          {block("answer", t.answer, sec.answer)}
          {block("comparison", t.comparison, sec.comparison)}
          {block("simple", t.simple, sec.simple)}
          {block("basis", t.basis, sec.basis)}
          {r.sources.length > 0 && (
            <section className="mb-5">
              <h3 className="mb-3 font-sans text-xs font-bold tracking-wider text-navy uppercase">{t.source}</h3>
              <div className="space-y-3">
                {r.sources.map((s) => <SourceCard key={s.index} s={s} id={`src-${r.message_id}-${s.index}`} />)}
              </div>
            </section>
          )}
          {block("important", t.important, sec.important)}
        </>
      )}
      {r.validation && !r.validation.passed && (
        <p className="mb-3 rounded-xl border border-proposed/20 bg-proposed/5 p-3 text-xs text-proposed">Jibu halikupita ukaguzi / The answer did not pass validation.</p>
      )}
      {withFeedback && !r.clarification_needed && (
        <div className="mt-4 flex flex-wrap items-center gap-4 border-t border-line pt-4">
          <button className="btn-quiet text-xs" onClick={() => { navigator.clipboard.writeText(r.answer); setCopied(true); }}>
            {copied ? t.copied : t.copy}
          </button>
          {rated ? <span className="text-xs text-muted">{t.thanks}</span> : (
            <>
              <button className="btn-quiet text-xs" onClick={() => rate(1)}>{t.helpful}</button>
              <button className="btn-quiet text-xs" onClick={() => rate(-1)}>{t.notHelpful}</button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
