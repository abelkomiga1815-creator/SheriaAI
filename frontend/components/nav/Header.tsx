"use client";
import Link from "next/link";
import { useState } from "react";
import { storedUser, User } from "@/lib/api";
import { Icon } from "@/components/ui/icons";

type HeaderProps = {
  user: User | null;
  onSignOut: () => void;
  onToggleSidebar: () => void;
  onOpenMobileDrawer: () => void;
  sidebarOpen: boolean;
  mobileDrawer: boolean;
  isMobile: boolean;
  title: string;
  pathname: string;
};

export default function Header({ user, onSignOut, onToggleSidebar, onOpenMobileDrawer, sidebarOpen, mobileDrawer, isMobile, title, pathname }: HeaderProps) {
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const isHome = pathname === "/";

  return (
    <header className="fixed top-0 left-0 right-0 z-40 glass-bar shrink-0" style={{ height: 64 }}>
      <div className="flex h-full items-center justify-between gap-2 px-4">
        <div className="flex items-center gap-3">
          <button
            onClick={isMobile ? onOpenMobileDrawer : onToggleSidebar}
            className="p-2 rounded-xl text-ink hover:bg-navySoft hover:text-navy transition-colors md:ml-0"
            aria-label={sidebarOpen ? "Collapse navigation" : "Open navigation"}
          >
            <Icon name="menu" className="w-5 h-5 text-navy" />
          </button>
          {!isHome && (
            <Link
              href="/"
              className="p-2 rounded-xl text-ink hover:bg-navySoft hover:text-navy transition-colors"
              title="Back to chat"
            >
              <Icon name="chevronLeft" className="w-5 h-5 text-navy" />
            </Link>
          )}
          <Link
            href="/"
            className={`flex items-center gap-2 font-serif font-bold text-navy tracking-tight ${
              isHome ? "text-navy" : "text-ink hover:text-navy"
            }`}
            title="SheriaAI Tanzania"
          >
            <div className="w-7 h-7 rounded-xl bg-navy flex items-center justify-center text-white text-[10px] font-bold">
              S
            </div>
            <span className="text-sm">Sheria<span className="text-blue">AI</span></span>
          </Link>
        </div>

        <div className="hidden md:flex items-center gap-4 shrink-0">
          <h1 className="text-sm font-semibold text-ink">{title}</h1>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {user ? (
            <div className="relative">
              <button
                onClick={() => setUserMenuOpen((v) => !v)}
                className="flex items-center gap-2 rounded-full p-1 text-muted hover:bg-navySoft hover:text-navy transition-colors"
                aria-haspopup="menu"
                aria-expanded={userMenuOpen}
              >
                <div className="w-7 h-7 rounded-full bg-navySoft flex items-center justify-center text-[10px] font-bold text-navy">
                  {(user.full_name || user.email).charAt(0).toUpperCase()}
                </div>
                <span className="hidden md:block text-xs font-medium text-ink">{user.full_name || user.email}</span>
                <Icon name="chevronDown" className="w-3 h-3 text-muted" />
              </button>
              {userMenuOpen && (
                <div className="absolute right-0 mt-2 w-48 rounded-xl border border-line bg-surface shadow-modal py-2 z-50">
                  <button
                    onClick={onSignOut}
                    className="w-full text-left px-3 py-2 text-sm text-red-800 hover:bg-red-50 flex items-center gap-2 rounded-lg"
                  >
                    <Icon name="logout" className="w-4 h-4" />
                    {user.full_name ? "Toka / Sign out" : "Toka / Sign out"}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link href="/login" className="btn-primary-text px-4 py-2">
              Ingia / Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
