import { BuildingIcon, GraduationCapIcon, LandmarkIcon, MapIcon, ShieldIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Navigate, useLocation, useNavigate } from "react-router"

import { useLogin, usePersonas } from "@/api/hooks"
import { LangToggle } from "@/components/LangToggle"
import { DemoBanner, ErrorState, Loading } from "@/components/States"
import { ApiError } from "@/lib/api"
import { useBi } from "@/lib/i18n-helpers"
import type { Persona } from "@/lib/types"

const ICONS: Record<Persona["role"], typeof GraduationCapIcon> = {
  teacher: GraduationCapIcon,
  hm: BuildingIcon,
  meo: MapIcon,
  deo: LandmarkIcon,
  admin: ShieldIcon,
}

export function LoginPage() {
  const { t } = useTranslation()
  const bi = useBi()
  const navigate = useNavigate()
  const location = useLocation() as { state?: { from?: string } }
  const personas = usePersonas()
  const login = useLogin()

  if (personas.error instanceof ApiError && personas.error.status === 401) return <Navigate to="/pin" replace />

  return (
    <div className="min-h-dvh bg-cream px-5 py-8">
      <div className="mx-auto max-w-lg space-y-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="font-heading text-3xl font-extrabold">{t("login.title")}</h1>
            <p className="text-sm text-muted-foreground">{t("login.subtitle")}</p>
          </div>
          <LangToggle />
        </div>
        <DemoBanner />
        {personas.isLoading ? <Loading /> : null}
        {personas.error && !(personas.error instanceof ApiError && personas.error.status === 401) ? (
          <ErrorState error={personas.error} onRetry={() => void personas.refetch()} />
        ) : null}
        <ul className="space-y-3">
          {personas.data?.map((p) => {
            const Icon = ICONS[p.role] ?? ShieldIcon
            return (
              <li key={p.id}>
                <button
                  type="button"
                  disabled={login.isPending}
                  onClick={() =>
                    login.mutate(p.id, {
                      onSuccess: () => navigate(location.state?.from && location.state.from !== "/login" ? location.state.from : "/", { replace: true }),
                    })
                  }
                  className="flex w-full items-center gap-4 rounded-2xl border bg-card p-4 text-left shadow-sm transition hover:border-saffron hover:shadow focus-visible:ring-4 focus-visible:ring-ring/40 disabled:opacity-60"
                >
                  <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-secondary text-secondary-foreground">
                    <Icon className="size-6" />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block font-heading text-lg font-bold">{bi(p.name)}</span>
                    <span className="block truncate text-sm text-muted-foreground">{bi(p.title)}</span>
                  </span>
                  <span className="rounded-full bg-muted px-2 py-0.5 text-xs font-semibold uppercase">{t(`login.role.${p.role}`)}</span>
                </button>
              </li>
            )
          })}
        </ul>
      </div>
    </div>
  )
}
