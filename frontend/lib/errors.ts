import type { ApiErrorType } from "@/lib/api";

export type Lang = "sw" | "en" | "auto";

export function resolveLang(lang: Lang): "sw" | "en" {
  if (lang === "auto") {
    if (typeof navigator !== "undefined") {
      const browserLang = (navigator.language || navigator.languages?.[0] || "").toLowerCase();
      if (browserLang.startsWith("sw")) return "sw";
    }
    return "en";
  }
  return lang;
}

const MESSAGES: Record<ApiErrorType, { sw: string; en: string }> = {
  network: {
    sw: "Rasingi ya mtandao haipo. Angalia sehemu kuu ya serveru na kode yako.",
    en: "Network unavailable. Please check the server and your connection.",
  },
  timeout: {
    sw: "Ombi limeanguka kwa muda. Jaribu tena pole pole.",
    en: "Request timed out. Please try again shortly.",
  },
  unauthorized: {
    sw: "Unaehitaji kuingia tena so as toendelee.",
    en: "Please sign in again to continue.",
  },
  forbidden: {
    sw: "Hauwezi hubiri / Access denied.",
    en: "Access denied.",
  },
  unprocessable: {
    sw: "Swali haliwezekani au si sahihi.",
    en: "The request is invalid or incomplete.",
  },
  llm_unavailable: {
    sw: "Huduma ya majibu haipatikani sasa. Vyanzo vya kisheria viliopatikana vimeonyesha hapa chini.",
    en: "The answer service is unavailable right now. The legal sources found are shown below.",
  },
  server: {
    sw: "Huduma imeshindwa. Jaribu tena baadaye.",
    en: "Server error. Please try again later.",
  },
  unknown: {
    sw: "Hitilafu ya fulani.",
    en: "An error occurred.",
  },
};

export function errorMessage(type: ApiErrorType, lang: Lang): string {
  return MESSAGES[type][lang === "en" ? "en" : "sw"];
}

export function isLangSw(lang: string | null | undefined): boolean {
  return lang !== "en";
}
