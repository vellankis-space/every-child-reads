import { BarChart3Icon, BookOpenIcon, HomeIcon, MicIcon, UserIcon, UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Navigate, NavLink, Outlet, useLocation } from "react-router"

import { useMe } from "@/api/hooks"
import { LangToggle } from "@/components/LangToggle"
import { DemoBanner, Loading } from "@/components/States"
import { ApiError } from "@/lib/api"
import { useBi } from "@/lib/i18n-helpers"
import { cn } from "@/lib/utils"

const OFFICIAL_ROLES = new Set(["hm", "meo", "deo", "admin"])

export function AppShell() {
  const { t } = useTranslation()
  const bi = useBi()
  const me = useMe()
  const location = useLocation()

  if (me.isLoading) return <Loading className="min-h-dvh" />
  if (me.error instanceof ApiError && me.error.status === 401) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  if (!me.data) return <Loading className="min-h-dvh" />
  const user = me.data
  const official = OFFICIAL_ROLES.has(user.role)

  const tabs = [
    ...(official
      ? [{ to: "/dashboard", icon: BarChart3Icon, label: t("nav.dashboard"), end: false }]
      : [{ to: "/", icon: HomeIcon, label: t("nav.home"), end: true }]),
    { to: "/classes", icon: UsersIcon, label: t("nav.classes") },
    { to: "/assess", icon: MicIcon, label: t("nav.assess") },
    { to: "/passages", icon: BookOpenIcon, label: t("nav.passages") },
    { to: "/me", icon: UserIcon, label: t("nav.me") },
  ]

  const fullscreen = /^\/assess\/new|^\/assessments\/\d+\/sheet/.test(location.pathname)

  return (
    <div className="min-h-dvh lg:flex">
      {/* Sidebar (desktop) */}
      <aside className="no-print hidden w-64 shrink-0 flex-col border-r bg-sidebar px-4 py-6 lg:flex">
        <div className="mb-6 px-2">
          <div className="font-heading text-2xl font-extrabold leading-tight text-saffron">{t("app.name")}</div>
          <div className="text-xs text-muted-foreground">{t("app.tagline")}</div>
        </div>
        <nav className="flex flex-col gap-1" aria-label="Main">
          {tabs.map((tab) => (
            <NavLink
              key={tab.to}
              to={tab.to}
              end={tab.end}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold text-sidebar-foreground/80 hover:bg-sidebar-accent",
                  isActive && "bg-sidebar-accent text-sidebar-accent-foreground",
                )
              }
            >
              <tab.icon className="size-5" />
              {tab.label}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto space-y-3 px-2">
          <DemoBanner />
          <div className="text-sm">
            <div className="font-semibold">{bi(user.name)}</div>
            <div className="text-xs text-muted-foreground">{bi(user.title)}</div>
          </div>
          <LangToggle />
        </div>
      </aside>

      <div className="flex min-h-dvh min-w-0 flex-1 flex-col overflow-x-clip">
        {!fullscreen ? (
          <header className="no-print sticky top-0 z-20 flex items-center justify-between gap-3 border-b bg-background/90 px-4 py-2 backdrop-blur short:static short:py-1 lg:hidden">
            <div className="min-w-0">
              {/* Wrap rather than cut the (long, Telugu) app name next to the 44 px language toggle. No overflow
                  clipping and a normal line height: Telugu vowel signs rise above the line box and would be cut off. */}
              <div className="font-heading text-lg leading-snug font-extrabold break-words text-saffron max-[359px]:text-base">{t("app.name")}</div>
              <div className="truncate text-[11px] text-muted-foreground">{bi(user.name)}</div>
            </div>
            <LangToggle />
          </header>
        ) : null}
        <main className={cn("mx-auto w-full max-w-5xl flex-1 px-4 py-4", !fullscreen && "pb-24 short:pb-16 lg:pb-8")}>
          <Outlet context={{ user }} />
        </main>
        {!fullscreen ? (
          <nav
            className="no-print fixed inset-x-0 bottom-0 z-20 grid border-t bg-card/95 backdrop-blur lg:hidden"
            style={{ gridTemplateColumns: `repeat(${tabs.length}, minmax(0, 1fr))`, paddingBottom: "env(safe-area-inset-bottom)" }}
            aria-label="Main"
          >
            {tabs.map((tab) => (
              <NavLink
                key={tab.to}
                to={tab.to}
                end={tab.end}
                className={({ isActive }) =>
                  cn(
                    "flex min-h-14 min-w-0 flex-col items-center justify-center gap-0.5 px-0.5 text-[11px] font-semibold text-muted-foreground short:min-h-11",
                    isActive && "text-saffron",
                  )
                }
              >
                <tab.icon className="size-5 shrink-0" />
                {/* Landscape phones: icons only, the label stays for screen readers. */}
                <span className={cn("max-w-full truncate leading-tight max-[374px]:text-[10px] short:sr-only", tabs.length > 5 && "tracking-tight")}>{tab.label}</span>
              </NavLink>
            ))}
          </nav>
        ) : null}
      </div>
    </div>
  )
}
