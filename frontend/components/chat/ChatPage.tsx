"use client";
import { useEffect, useRef, useState } from "react";
import AnswerView from "@/components/AnswerView";
import { api } from "@/lib/api";
import { errorMessage, isLangSw } from "@/lib/errors";
import { useRequireUser } from "@/lib/auth";
import { useShell } from "@/components/shell/Shell";
import { Icon } from "@/components/ui/icons";

type Msg = { role: "user" | "assistant"; text: string; result?: any };

const SUGGESTIONS = [
  { sw: "Rais wa Tanzania ana mamlaka gani?", en: "What powers does the President of Tanzania have?" },
  { sw: "Mambo ya Muungano ni yapi?", en: "What is the Union between Tanganyika and Zanzibar?" },
  { sw: "Tofauti kati ya Katiba ya 1977 na 2014 kuhusu Serikali ni zipi?", en: "How do the 1977 and 2014 Constitutions differ on government?" },
  { sw: "Nina haki gani nikichumwa na polisi?", en: "What are my rights if I am arrested by the police?" },
];

export default function ChatPage() {
  const user = useRequireUser();
  const { lang: shellLang, convs, active, setActive, refreshConvs, legalContext } = useShell();
  const end = useRef<HTMLDivElement>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const lang = isLangSw(shellLang) ? "sw" : "en";

  useEffect(() => {
    if (!active) { setMsgs([]); return; }
    let cancelled = false;
    api<any>(`/api/conversations/${active}`)
      .then((d: any) => {
        if (cancelled) return;
        setMsgs(
          d.messages.map((m: any) =>
            m.role === "user"
              ? { role: "user", text: m.content }
              : {
                  role: "assistant",
                  text: m.content,
                  result: {
                    message_id: m.id,
                    answer: m.content,
                    sections: m.meta?.sections || { answer: m.content },
                    sources: m.meta?.sources || [],
                    mode: m.mode,
                    language: m.language || lang,
                    high_risk: !!m.meta?.high_risk,
                    low_confidence: m.low_confidence,
                    insufficient_evidence: !!m.meta?.insufficient,
                    clarification_needed: !!m.meta?.clarification_needed,
                    validation: m.meta?.validation || { passed: true, issues: [] },
                  },
                }
          )
        );
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [active, lang]);

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [msgs, busy]);

  async function send(q?: string) {
    const message = (q ?? text).trim();
    if (!message || message.length < 2 || busy) return;
    setText("");
    setError("");
    setBusy(true);
    setMsgs((m) => [...m, { role: "user", text: message }]);
    end.current?.scrollIntoView({ block: "end" });
    try {
      const r = await api<any>("/api/chat", {
        body: { message, conversation_id: active ?? null, mode_hint: legalContext || null, language: lang },
      });
      setActive(r.conversation_id);
      await refreshConvs();
      setMsgs((m) => [...m, { role: "assistant", text: r.answer, result: r }]);
    } catch (e: any) {
      setError(errorMessage(e?.type || "unknown", lang));
    } finally {
      setBusy(false);
    }
  }

  const t = {
    sw: {
      disclaimer: "Hii ni taarifa ya kisheria kwa elimu, si ushauri wa wakili. Majibu yanatokana na vyanzo vilivyotajwa.",
      welcome: "Uliza swali la sheria",
      welcomeSub: "Jibu lolote linaonyesha Ibara/Kifungu na chanzo chake, na hadhi ya hati (inayotumika, pendekezo, au historia).",
      askPlaceholder: "Andika swali lako la sheria hapa",
      send: "Tuma",
      sending: "Inapakiwa...",
      processing: "Natafuta vyanzo na kutengeneza jibu...",
    },
    en: {
      disclaimer: "This is legal information for education only; it is not advice from a lawyer.",
      welcome: "Ask a legal question",
      welcomeSub: "Answers cite the Article/Section and source, with its legal status (in force, proposed, or historical).",
      askPlaceholder: "Type your legal question here",
      send: "Send",
      sending: "Sending...",
      processing: "Searching sources and drafting an answer...",
    },
  }[lang];

  const isEmpty = msgs.length === 0 && !active;

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto pb-28 relative">
        {isEmpty ? (
          <WelcomeScreen t={t} SUGGESTIONS={SUGGESTIONS} onSuggest={(s: string) => send(s)} />
        ) : (
          <>
            <div className="mb-5 rounded-xl border border-line bg-surface p-4 text-xs text-muted">
              {t.disclaimer}
            </div>
            <div className="space-y-5" aria-live="polite">
              {msgs.map((m, i) => (
                <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
                  {m.role === "user" ? (
                    <div className="bubble-user">{m.text}</div>
                  ) : (
                    <div className="bubble-assistant max-w-[76%]">
                      <AnswerView r={m.result} />
                    </div>
                  )}
                </div>
              ))}
              {busy && (
                <div className="flex justify-start">
                  <div className="bubble-assistant max-w-[76%] border-none bg-transparent shadow-none p-0">
                    <div className="flex items-center gap-2 p-3">
                      <div className="w-3 h-3 rounded-full bg-blue animate-pulse" />
                      <span className="text-sm text-muted">{t.processing}</span>
                    </div>
                  </div>
                </div>
              )}
              {error && (
                <div className="flex justify-start">
                  <div className="rounded-xl border border-red-100 bg-red-50 p-4 text-sm text-red-800 max-w-[76%]">
                    {error}
                  </div>
                </div>
              )}
              <div ref={end} />
            </div>
          </>
        )}
      </div>

      <Composer
        t={t}
        text={text}
        setText={setText}
        busy={busy}
        onSend={() => send()}
        onKeyDown={(e: React.KeyboardEvent<HTMLTextAreaElement>) => {
          if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
        }}
      />
    </div>
  );
}

function WelcomeScreen({ t, SUGGESTIONS, onSuggest }: { t: any; SUGGESTIONS: any[]; onSuggest: (s: string) => void }) {
  return (
    <div className="flex flex-col items-center justify-center h-full text-center px-6">
      <div className="inline-flex items-center gap-2 rounded-xl border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-muted">
        <Icon name="monitor" className="w-3 h-3 text-navy" /> S
      </div>
      <h1 className="mt-8 mb-2 font-serif text-4xl font-bold text-ink">{t.welcome}</h1>
      <p className="mb-10 max-w-xl text-muted leading-7">{t.welcomeSub}</p>
      <div className="grid w-full max-w-3xl grid-cols-1 sm:grid-cols-2 gap-3">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.sw}
            onClick={() => onSuggest(s.sw)}
            className="flex items-center gap-3 rounded-xl border border-line bg-surface px-4 py-4 text-left text-sm font-medium text-ink hover:bg-navySoft hover:border-navy/30 hover:text-navy transition-all duration-200"
          >
            <div className="w-8 h-8 rounded-lg bg-navySoft flex items-center justify-center text-navy text-xs font-bold">
              <Icon name="chevronRight" className="w-4 h-4" />
            </div>
            <div className="flex-1 text-left">
              <span className="font-serif">{s.sw}</span>
              <p className="text-[11px] text-muted mt-0.5">{s.en}</p>
            </div>
          </button>
        ))}
      </div>
    </div>
  );
}

function Composer({
  t,
  text,
  setText,
  busy,
  onSend,
  onKeyDown,
}: {
  t: any; text: string; setText: (v: string) => void;
  busy: boolean; onSend: () => void; onKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
}) {
  const disabled = busy || !text.trim();
  return (
    <div className="sticky bottom-0 z-40 flex w-full flex-col bg-surface/90 backdrop-blur-md border-t border-line pt-3 pb-4">
      <div className="px-4 flex items-end gap-3 bg-surface/60 backdrop-blur-sm pb-3">
        <button onClick={onSend} className={`btn btn-primary px-5 ${disabled ? "opacity-50 cursor-not-allowed" : ""}`} disabled={disabled}>
          {busy ? t.sending : t.send}
        </button>
      </div>
      <div className="px-4 pb-2">
        <textarea
          className="input resize-none border-transparent rounded-none focus:ring-0 focus:border-transparent hover:border-line"
          rows={2}
          maxLength={2000}
          value={text}
          placeholder={t.askPlaceholder}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
        />
      </div>
    </div>
  );
}
