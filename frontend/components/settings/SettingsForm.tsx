"use client";
import { useShell } from "@/components/shell/Shell";
import type { Lang } from "@/lib/errors";
import { Icon } from "@/components/ui/icons";

export default function SettingsForm() {
  const { lang, setLang, theme, setTheme, resolvedLang } = useShell();
  const isSw = resolvedLang !== "en";

  const LANGUAGE_OPTIONS: { value: Lang; label: { sw: string; en: string } }[] = [
    { value: "sw", label: { sw: "Kiswahili", en: "Kiswahili" } },
    { value: "en", label: { sw: "English", en: "English" } },
    { value: "auto", label: { sw: "Auto", en: "Auto" } },
  ];

  const THEME_OPTIONS: { value: "light" | "dark" | "system"; label: { sw: string; en: string }; icon: string }[] = [
    { value: "light", label: { sw: "Light", en: "Light" }, icon: "sun" },
    { value: "dark", label: { sw: "Dark", en: "Dark" }, icon: "moon" },
    { value: "system", label: { sw: "System", en: "System" }, icon: "monitor" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <a
          href="/"
          className="p-2 rounded-xl text-ink hover:bg-navySoft hover:text-navy transition-colors"
        >
          <Icon name="chevronLeft" className="w-5 h-5 text-navy" />
        </a>
        <h1 className="font-serif text-3xl font-bold text-ink">
          {isSw ? "Mipangilio" : "Settings"}
        </h1>
      </div>

      <section className="card">
        <h2 className="mb-4 font-serif text-xl font-bold text-ink">
          {isSw ? "Lugha ya kwenye mfumo" : "Interface language"}
        </h2>
        <div className="space-y-2">
          {LANGUAGE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setLang(opt.value)}
              className={`w-full flex items-center justify-between px-4 py-3 rounded-xl border transition-all duration-200 ${
                lang === opt.value
                  ? "bg-navySoft border-navy text-navy font-semibold"
                  : "border-line bg-surface text-ink hover:bg-navySoft/50 hover:text-navy"
              }`}
            >
              <span>{isSw ? opt.label.sw : opt.label.en}</span>
              {lang === opt.value && <Icon name="chevronRight" className="w-4 h-4 text-navy" />}
            </button>
          ))}
        </div>
        <p className="mt-3 text-xs text-muted">
          {isSw
            ? "Hii itaewezesha kuweka lugha ya kwenye mfumo. Jibu la AI litatamka na lugha yako ya swali."
            : "This sets the interface language. AI responses follow your question language."}
        </p>
      </section>

      <section className="card">
        <h2 className="mb-4 font-serif text-xl font-bold text-ink">
          {isSw ? "Mwelekeo wa rangi" : "Appearance"}
        </h2>
        <div className="space-y-2">
          {THEME_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              onClick={() => setTheme(opt.value)}
              className={`w-full flex items-center justify-between px-4 py-3 rounded-xl border transition-all duration-200 ${
                theme === opt.value
                  ? "bg-navySoft border-navy text-navy font-semibold"
                  : "border-line bg-surface text-ink hover:bg-navySoft/50 hover:text-navy"
              }`}
            >
              <div className="flex items-center gap-3">
                <Icon name={opt.icon} className={`w-5 h-5 ${theme === opt.value ? "text-navy" : "text-muted"}`} />
                <span>{isSw ? opt.label.sw : opt.label.en}</span>
              </div>
              {theme === opt.value && <Icon name="chevronRight" className="w-4 h-4 text-navy" />}
            </button>
          ))}
        </div>
        <p className="mt-3 text-xs text-muted">
          {isSw
            ? "Sun icon = Light mode, Moon icon = Dark mode. System follows your device preference."
            : "Sun icon = Light mode, Moon icon = Dark mode. System follows your device preference."}
        </p>
      </section>

      <p className="text-xs text-muted">
        {isSw
          ? "Mipangilio hii yanaumulizwa na kuondokwa kwenye kifurushi chako. Yatakuwa sawa baada ya kuendeleza kurasa tena au kuingia tena."
          : "Preferences are saved to your device and restored after reload or re-login."}
      </p>
    </div>
  );
}
