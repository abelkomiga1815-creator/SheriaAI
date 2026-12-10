"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Dispatch, SetStateAction } from "react";
import { clearTokens, storedUser, User } from "@/lib/api";
import { Icon } from "@/components/ui/icons";

type Conv = { id: number; title: string };
type Lang = "sw" | "en";

const LEGAL_CONTEXTS: { value: string; label: { sw: string; en: string } }[] = [
  { value: "", label: { sw: "Otomatiki", en: "Auto" } },
  { value: "current", label: { sw: "Sheria ya sasa", en: "Current law" } },
  { value: "proposed", label: { sw: "Katiba Inayopendekezwa 2014", en: "Proposed constitution 2014" } },
  { value: "historical", label: { sw: "Historia", en: "History" } },
  { value: "union", label: { sw: "Muungano", en: "Union" } },
];

const LEGAL_CONTEXT_TITLE = { sw: "Mtaala wa kisheria", en: "Legal Context" };

type NavItem = {
  href: string;
  label: { sw: string; en: string };
  icon: keyof typeof import("@/components/ui/icons").ICON_MAP;
};

const NAV_ITEMS: NavItem[] = [
  { href: "/", label: { sw: "Uliza / Ask", en: "Ask a question" }, icon: "chat" },
  { href: "/compare", label: { sw: "Linganisha", en: "Compare laws" }, icon: "scale" },
  { href: "/laws", label: { sw: "Sheria", en: "Legal library" }, icon: "book" },
];

const SETTINGS_LABEL = { sw: "Mipangilio", en: "Settings" };

export default function Sidebar({
  lang,
  convs,
  active,
  onNewChat,
  onDeleteConversation,
  setActive,
  legalContext,
  setLegalContext,
  isOpen,
  onClose,
}: {
  lang: Lang;
  convs: Conv[];
  active: number | null;
  onNewChat: () => void;
  onDeleteConversation: (id: number) => void;
  setActive: Dispatch<SetStateAction<number | null>>;
  legalContext: string;
  setLegalContext: (next: string) => void;
  isOpen: boolean;
  onClose?: () => void;
}) {
  const user: User | null = storedUser();
  const router = useRouter();
  const pathname = usePathname();
  const role = user?.role;
  const isSw = lang !== "en";

  const tNew = isSw ? "Mazungumzo mapya" : "New chat";
  const tHistory = isSw ? "Historia ya mazungumzo" : "Chat history";
  const tDelete = isSw ? "Futa" : "Delete";
  const tSignOut = isSw ? "Toka" : "Sign out";

  const adminItem = role === "admin"
    ? { href: "/admin", label: { sw: "Usimamizi", en: "Admin" }, icon: "shield" as const }
    : null;

  const handleClose = () => { onClose?.(); };

  return (
    <aside
      className={`flex flex-col h-full border-r border-line bg-surface transition-all duration-300 ease-smooth ${
        isOpen ? "opacity-100" : "opacity-0 pointer-events-none"
      }`}
      style={{ width: 260 }}
      aria-label="Main navigation"
    >
      {/* A. Sidebar header — logo/branding. Hamburger toggle lives in the app header. */}
      <div className="flex items-center justify-between h-14 px-4 border-b border-line shrink-0">
        <Link
          href="/"
          className="flex items-center gap-2 font-serif font-bold text-navy tracking-tight"
          title="SheriaAI Tanzania"
        >
          <div className="w-8 h-8 rounded-xl bg-navy flex items-center justify-center text-white text-xs font-bold">
            S
          </div>
          <span>Sheria<span className="text-blue">AI</span></span>
        </Link>
        {isOpen && (
          <button
            onClick={handleClose}
            className="p-1.5 rounded-lg text-muted hover:bg-navySoft hover:text-navy transition-colors"
            aria-label="Collapse sidebar"
          >
            <Icon name="chevronLeft" className="text-navy" />
          </button>
        )}
      </div>

      {/* B. Scrollable navigation region */}
      <div className="flex-1 min-h-0 overflow-y-auto py-4 space-y-3 sidebar-scroll">
        {isOpen && (
          <>
            <button
              onClick={() => { onNewChat(); handleClose(); }}
              className="w-full btn-primary mb-1 text-left px-4 py-3 text-sm"
            >
              <Icon name="chat" className="w-4 h-4 mr-2" /> {tNew}
            </button>

            <h2 className="px-4 mb-2 text-[10px] font-bold text-muted uppercase tracking-wider">
              {tHistory}
            </h2>
            {convs.length === 0 && (
              <p className="px-4 text-xs text-muted">{isSw ? "Hakuna mazungumzo yaliyopandishwa." : "No conversations yet."}</p>
            )}
            <ul className="space-y-0.5">
              {convs.map((c) => (
                <li key={c.id}>
                  <button
                    onClick={(e) => { e.stopPropagation(); setActive(c.id); handleClose(); }}
                    className={`flex items-center justify-between w-full px-3 py-2 text-left rounded-xl text-sm transition-colors ${
                      active === c.id
                        ? "sidebar-link-active"
                        : "text-muted hover:bg-navySoft/50 hover:text-navy"
                    }`}
                  >
                    <span className="line-clamp-1 min-w-0 flex-1">{c.title}</span>
                    <button
                      onClick={(e) => { e.stopPropagation(); onDeleteConversation(c.id); }}
                      className="p-1.5 text-xs text-muted opacity-0 group-hover:opacity-100 rounded-lg hover:bg-red-50 text-red-600"
                      aria-label={`${tDelete} ${c.title}`}
                    >
                      <Icon name="delete" className="w-3 h-3" />
                    </button>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}

        <div className="border-t border-line pt-4 space-y-1">
          {[...NAV_ITEMS, ...(adminItem ? [adminItem] : [])].map((item) => {
            const activeItem = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={handleClose}
                className={`sidebar-link ${
                  activeItem ? "sidebar-link-active" : "text-muted hover:bg-navySoft/50 hover:text-navy"
                }`}
              >
                <Icon name={item.icon} className={`w-4 h-4 ${activeItem ? "text-navy" : "text-muted"}`} />
                <span className={`flex-1 min-w-0 ${activeItem ? "font-semibold text-navy" : "text-muted"}`}>
                  {isSw ? item.label.sw : item.label.en}
                </span>
              </Link>
            );
          })}
        </div>

        <div className="border-t border-line pt-6 space-y-1">
          <h2 className="px-4 mb-2 text-[10px] font-bold text-muted uppercase tracking-wider">
            {LEGAL_CONTEXT_TITLE[isSw ? "sw" : "en"]}
          </h2>
          <div className="space-y-1 px-2">
            {LEGAL_CONTEXTS.map((ctx) => (
              <button
                key={ctx.value}
                onClick={() => setLegalContext(ctx.value)}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-sm transition-colors ${
                  legalContext === ctx.value
                    ? "bg-navySoft border-r-2 border-navy text-navy font-semibold"
                    : "text-muted hover:bg-navySoft/50 hover:text-navy"
                }`}
              >
                <span>{isSw ? ctx.label.sw : ctx.label.en}</span>
                {legalContext === ctx.value && <Icon name="chevronRight" className="w-3 h-3 text-navy" />}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* C. Fixed bottom region — Settings, account, Sign Out (always visible) */}
      <div className="p-4 border-t border-line shrink-0">
        <Link
          href="/settings"
          onClick={handleClose}
          className={`sidebar-link ${pathname === "/settings" ? "sidebar-link-active" : "text-muted hover:bg-navySoft/50 hover:text-navy"}`}
        >
          <Icon name="settings" className={`w-4 h-4 ${pathname === "/settings" ? "text-navy" : "text-muted"}`} />
          <span className={`flex-1 min-w-0 ${pathname === "/settings" ? "font-semibold text-navy" : "text-muted"}`}>
            {SETTINGS_LABEL[isSw ? "sw" : "en"]}
          </span>
        </Link>

        {user ? (
          <div className="mt-4 space-y-3">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-navySoft flex items-center justify-center text-xs font-bold text-navy">
                {(user.full_name || user.email).charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-semibold text-ink truncate">{user.full_name || user.email}</div>
                <div className="text-[10px] text-muted truncate">{user.email}</div>
              </div>
            </div>
            <button
              onClick={() => {
                clearTokens();
                router.replace("/login");
              }}
              className="w-full btn-danger text-[11px] py-2"
            >
              {tSignOut}
            </button>
          </div>
        ) : null}
      </div>
    </aside>
  );
}
