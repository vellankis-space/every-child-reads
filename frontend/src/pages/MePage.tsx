import { CpuIcon, LogOutIcon, ShieldCheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { useNavigate, useOutletContext } from "react-router"

import { useLogout, useMeta, usePrivacy, useSpeechStatus, useWarmup } from "@/api/hooks"
import { LangToggle } from "@/components/LangToggle"
import { DemoBanner } from "@/components/States"
import { Button } from "@/components/ui/button"
import { useBi } from "@/lib/i18n-helpers"
import type { Persona } from "@/lib/types"
import { cn } from "@/lib/utils"

export function MePage() {
  const { t } = useTranslation()
  const bi = useBi()
  const navigate = useNavigate()
  const { user } = useOutletContext<{ user: Persona }>()
  const meta = useMeta()
  const speech = useSpeechStatus()
  const privacy = usePrivacy()
  const warmup = useWarmup()
  const logout = useLogout()

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-extrabold">{bi(user.name)}</h1>
        <p className="text-sm text-muted-foreground">{bi(user.title)}</p>
      </div>
      <DemoBanner />

      <section className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border bg-card p-4">
        <span className="font-semibold">{t("me.uiLanguage")}</span>
        <LangToggle />
      </section>

      <section className="space-y-3 rounded-2xl border bg-card p-4">
        <h2 className="flex items-center gap-2 font-heading text-lg font-bold">
          <ShieldCheckIcon className="size-5 text-mark-read" /> {t("me.privacy")}
        </h2>
        {privacy.data ? <p className="text-sm">{bi(privacy.data.statement)}</p> : null}
        <p className="text-sm text-muted-foreground">{t("me.privacyBody", { days: privacy.data?.audio_retention_days ?? 7 })}</p>
      </section>

      <section className="space-y-3 rounded-2xl border bg-card p-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 font-heading text-lg font-bold">
            <CpuIcon className="size-5" /> {t("me.speech")}
          </h2>
          <Button variant="outline" size="sm" disabled={warmup.isPending} onClick={() => warmup.mutate()}>
            {t("me.warmup")}
          </Button>
        </div>
        {speech.data ? (
          <>
            <p className="text-xs text-muted-foreground">
              {t("me.profile")}: <span className="font-semibold text-foreground">{speech.data.profile}</span>
              {!speech.data.asr_enabled ? " · ASR off" : ""}
            </p>
            <ul className="divide-y text-sm">
              {Object.values(speech.data.providers).map((p) => (
                <li key={p.name} className="flex items-center justify-between gap-2 py-2">
                  <span className="min-w-0 flex-1">
                    <span className="block font-semibold break-all">{p.name}</span>
                    <span className="block text-xs break-all text-muted-foreground">{p.model}</span>
                  </span>
                  <span className={cn("max-w-[55%] rounded-full px-2 py-0.5 text-right text-xs font-semibold break-all", p.loaded ? "bg-mark-read/10 text-mark-read" : "bg-muted text-muted-foreground")}>
                    {p.loaded ? `${t("me.loaded")}${p.device ? ` · ${p.device}` : ""}` : t("me.notLoaded")}
                  </span>
                </li>
              ))}
            </ul>
            {warmup.data ? <p className="text-xs break-words text-muted-foreground">{Object.entries(warmup.data.timings).map(([k, v]) => `${k} ${v}s`).join(" · ")}</p> : null}
          </>
        ) : null}
        {meta.data ? (
          <p className="text-[11px] break-all text-muted-foreground">
            {t("me.rules")}: {meta.data.rules_version}
          </p>
        ) : null}
      </section>

      <section className="rounded-2xl border bg-card p-4 text-sm">
        <h2 className="font-heading text-lg font-bold">{t("me.about")}</h2>
        <p className="text-muted-foreground">{t("me.aboutBody")}</p>
      </section>

      <Button
        variant="outline"
        className="h-12 w-full rounded-xl"
        onClick={() => logout.mutate(undefined, { onSuccess: () => navigate("/login", { replace: true }) })}
      >
        <LogOutIcon /> {t("nav.logout")}
      </Button>
    </div>
  )
}
