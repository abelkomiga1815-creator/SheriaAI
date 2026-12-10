"use client";
import { createContext, useContext, useEffect, useState, ReactNode, useCallback } from "react";
import { useRouter, usePathname } from "next/navigation";
import { api, clearTokens, storedUser, User } from "@/lib/api";
import Sidebar from "@/components/nav/Sidebar";
import Header from "@/components/nav/Header";
import ThemeProvider from "@/components/theme/ThemeProvider";
import type { Lang } from "@/lib/errors";
import { resolveLang } from "@/lib/errors";
import { useTheme } from "@/components/theme/ThemeProvider";

type Conv = { id: number; title: string };

type ShellValue = {
  lang: Lang;
  setLang: (next: Lang) => void;
  resolvedLang: "sw" | "en";
  theme: "light" | "dark" | "system";
  setTheme: (next: "light" | "dark" | "system") => void;
  resolved: "light" | "dark";
  convs: Conv[];
  active: number | null;
  setActive: (id: number | null) => void;
  refreshConvs: () => void;
  onNewChat: () => void;
  onDeleteConversation: (id: number) => void;
  legalContext: string;
  setLegalContext: (next: string) => void;
};

const ShellContext = createContext<ShellValue | null>(null);
export function useShell() {
  const ctx = useContext(ShellContext);
  if (!ctx) throw new Error("useShell must be used within a Shell");
  return ctx;
}

type ShellProps = { children: ReactNode; title?: string; className?: string };

function ShellInner({ children, title = "SheriaAI Tanzania", className }: ShellProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { theme, setTheme, resolved } = useTheme();
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileDrawer, setMobileDrawer] = useState(false);
  const [lang, setLang] = useState<Lang>("auto");
  const [legalContext, setLegalContext] = useState<string>("");
  const [convs, setConvs] = useState<Conv[]>([]);
  const [active, setActive] = useState<number | null>(null);
  const user: User | null = storedUser();

  const resolvedLang = resolveLang(lang);

  useEffect(() => {
    const ls = localStorage.getItem("sheria_lang");
    if (ls === "sw" || ls === "en" || ls === "auto") setLang(ls);
    const ctx = localStorage.getItem("sheria_legal_context");
    if (ctx !== null) setLegalContext(ctx);
    const sidebarPref = localStorage.getItem("sheria_sidebar");
    if (sidebarPref === "closed") setSidebarOpen(false);
  }, []);

  useEffect(() => {
    if (!user) return;
    api<Conv[]>("/api/conversations").then(setConvs).catch(() => setConvs([]));
  }, [user]);

  const handleLangChange = (next: Lang) => {
    setLang(next);
    localStorage.setItem("sheria_lang", next);
  };

  const handleLegalContextChange = (next: string) => {
    setLegalContext(next);
    localStorage.setItem("sheria_legal_context", next);
  };

  const handleSignOut = () => {
    clearTokens();
    router.replace("/login");
  };

  const handleNewChat = useCallback(() => setActive(null), []);

  const handleDelete = async (id: number) => {
    try {
      await api(`/api/conversations/${id}`, { method: "DELETE" });
      setConvs((prev) => prev.filter((c) => c.id !== id));
      if (active === id) setActive(null);
    } catch {}
  };

  const refreshConvs = async () => {
    if (!user) return;
    api<Conv[]>("/api/conversations").then(setConvs).catch(() => setConvs([]));
  };

  const isMobile = typeof window !== "undefined" ? window.innerWidth < 768 : false;

  const value: ShellValue = {
    lang,
    setLang: handleLangChange,
    resolvedLang,
    theme,
    setTheme,
    resolved,
    convs,
    active,
    setActive,
    refreshConvs,
    onNewChat: handleNewChat,
    onDeleteConversation: handleDelete,
    legalContext,
    setLegalContext: handleLegalContextChange,
  };

  return (
    <ShellContext.Provider value={value}>
      <div
        className={`flex h-screen flex-col overflow-hidden ${className || ""}`}
        onClick={() => {
          if (isMobile && mobileDrawer) setMobileDrawer(false);
        }}
      >
        <Header
          user={user}
          onSignOut={handleSignOut}
          onToggleSidebar={() => setSidebarOpen((v) => !v)}
          onOpenMobileDrawer={() => setMobileDrawer((v) => !v)}
          sidebarOpen={sidebarOpen}
          mobileDrawer={mobileDrawer}
          isMobile={isMobile}
          title={title}
          pathname={pathname}
        />
        <div className="flex-1 flex overflow-hidden relative">
          {!isMobile && (
            <aside
              className={`fixed inset-y-0 left-0 z-20 flex flex-col border-r border-line bg-surface transition-all duration-300 ease-smooth ${
                sidebarOpen ? "translate-x-0" : "-translate-x-full"
              }`}
              style={{ width: 260 }}
              aria-label="Main navigation"
            >
              <Sidebar
                lang={resolvedLang}
                convs={convs}
                active={active}
                onNewChat={handleNewChat}
                onDeleteConversation={handleDelete}
                setActive={setActive}
                legalContext={legalContext}
                setLegalContext={handleLegalContextChange}
                isOpen={sidebarOpen}
              />
            </aside>
          )}
          {isMobile && mobileDrawer && (
            <>
              <aside
                className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-line bg-surface transform transition-transform duration-300 ease-smooth translate-x-0`}
                style={{ width: 280 }}
                aria-label="Main navigation"
              >
              <Sidebar
                lang={resolvedLang}
                convs={convs}
                active={active}
                onNewChat={handleNewChat}
                onDeleteConversation={handleDelete}
                setActive={setActive}
                legalContext={legalContext}
                setLegalContext={handleLegalContextChange}
                isOpen
                onClose={() => setMobileDrawer(false)}
              />
              </aside>
              <div
                className="fixed inset-0 z-30 bg-black/40 backdrop-blur-sm transition-opacity duration-300"
                aria-hidden="true"
                onClick={() => setMobileDrawer(false)}
              />
            </>
          )}
          <main
            className={`flex-1 overflow-y-auto pt-[64px] transition-all duration-300 ease-smooth ${
              isMobile ? "ml-0" : sidebarOpen ? "ml-[260px]" : "ml-0"
            }`}
          >
            <div className="px-4 pb-8">{children}</div>
          </main>
        </div>
      </div>
    </ShellContext.Provider>
  );
}

export default function Shell({ children, title, className }: ShellProps) {
  return (
    <ThemeProvider>
      <ShellInner title={title} className={className}>
        {children}
      </ShellInner>
    </ThemeProvider>
  );
}
