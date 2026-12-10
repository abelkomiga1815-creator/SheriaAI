const ICON_MAP: Record<string, React.ComponentType<{ className?: string }>> = {};

export { ICON_MAP };

function register(name: string, Comp: React.ComponentType<{ className?: string }>) {
  ICON_MAP[name] = Comp;
}

function Svg({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <svg
      className={`w-5 h-5 shrink-0 ${className || ""}`}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {children}
    </svg>
  );
}

register("home", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
    <polyline points="9 22 9 12 15 12 15 22" />
  </Svg>
));
register("chat", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
  </Svg>
));
register("history", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <polyline points="16 11 13 8 8 11" />
    <line x1="12" x2="12" y1="8" y2="12" />
    <path d="M12 8V1M12 12l1-1" />
  </Svg>
));
register("scale", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M7 10v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6" />
    <line x1="3" x2="21" y1="15" y2="15" />
    <line x1="7" x2="19" y1="9" y2="9" />
  </Svg>
));
register("book", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z" />
    <path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z" />
  </Svg>
));
register("shield", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
  </Svg>
));
register("logout", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
    <polyline points="16 17 21 12 16 7" />
    <line x1="21" x2="9" y2="12" y1="12" />
  </Svg>
));
register("menu", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <line x1="3" x2="21" y1="12" y2="12" />
    <line x1="3" x2="21" y1="6" y2="6" />
    <line x1="3" x2="21" y1="18" y2="18" />
  </Svg>
));
register("chevronDown", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <polyline points="6 9 12 15 18 9" />
  </Svg>
));
register("chevronLeft", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <polyline points="15 18 9 12 15 6" />
  </Svg>
));
register("chevronRight", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <polyline points="9 18 15 12 9 6" />
  </Svg>
));
register("user", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" />
    <circle cx="12" cy="7" r="4" />
  </Svg>
));
register("delete", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <polyline points="3 6 5 6 21 6" />
    <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
  </Svg>
));
register("language", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M8 11a3 3 0 0 1 0 6H7a4 4 0 0 1-4-4v-2a4 4 0 0 1 4-4z" />
    <circle cx="19" cy="7" r="3" />
    <path d="M22 19v-5a4 4 0 0 0-4-4H9" />
  </Svg>
));
register("sun", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <circle cx="12" cy="12" r="5" />
    <line x1="12" x2="12" y1="1" y2="3" />
    <line x1="12" x2="12" y1="21" y2="23" />
    <line x1="4.22" x2="5.64" y1="4.22" y2="5.64" />
    <line x1="18.36" x2="19.78" y1="18.36" y2="19.78" />
    <line x1="1" x2="3" y1="12" y2="12" />
    <line x1="21" x2="23" y1="12" y2="12" />
    <line x1="4.22" x2="5.64" y1="19.78" y2="18.36" />
    <line x1="18.36" x2="19.78" y1="5.64" y2="4.22" />
  </Svg>
));
register("moon", ({ className }: { className?: string }) => (
  <Svg className={className}>
    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
  </Svg>
));
register("monitor", ({ className }: { className?: string }) => (
    <Svg className={className}>
      <rect width="20" height="13" x="2" y="7" rx="2" ry="2" />
      <line x1="12" x2="12" y1="22" y2="2" />
      <path d="M22 12h-4" />
    </Svg>
  ));
register("settings", ({ className }: { className?: string }) => (
    <Svg className={className}>
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1" />
    </Svg>
  ));

export function Icon({ name, className }: { name: string; className?: string }) {
  const Comp = ICON_MAP[name] || ICON_MAP["chat"];
  return <Comp className={className} />;
}
