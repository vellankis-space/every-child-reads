import { ArrowRightIcon, MicIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Link, Navigate, useOutletContext } from "react-router"

import { useClassrooms, useDashboard } from "@/api/hooks"
import { LevelBadge, levelColor } from "@/components/LevelBadge"
import { DemoBanner, EmptyState, ErrorState, Loading } from "@/components/States"
import { StatChip } from "@/components/StatChip"
import { Button } from "@/components/ui/button"
import { formatDate, useBi, useUiLang } from "@/lib/i18n-helpers"
import type { Persona } from "@/lib/types"

export function HomePage() {
  const { user } = useOutletContext<{ user: Persona }>()
  if (user.role !== "teacher") return <Navigate to="/dashboard" replace />
  return <TeacherHome user={user} />
}

function TeacherHome({ user }: { user: Persona }) {
  const { t } = useTranslation()
  const bi = useBi()
  const uiLang = useUiLang()
  const classrooms = useClassrooms()
  const classroom = classrooms.data?.[0]
  const dash = useDashboard({ scope_type: "classroom", scope_id: classroom?.id, lang: "te" })

  if (classrooms.isLoading) return <Loading />
  if (classrooms.error) return <ErrorState error={classrooms.error} onRetry={() => void classrooms.refetch()} />
  if (!classroom) return <EmptyState title={t("classes.noClasses")} />

  const k = dash.data?.kpis
  const dist = k?.distribution ?? {}
  const ladder = dash.data?.ladder ?? []
  const colors = dash.data?.colors
  const total = k?.students_total ?? 0

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-extrabold">{t("home.greeting", { name: bi(user.name).split(" ")[0] })}</h1>
        <p className="text-sm text-muted-foreground">
          {classroom.label} · {bi(classroom.school?.name)}
        </p>
      </div>
      <DemoBanner />

      <Link
        to={`/assess?classroom=${classroom.id}`}
        className="btn-chunky flex items-center justify-center gap-3 no-underline"
      >
        <MicIcon className="size-6" /> {t("home.startAssessment")}
      </Link>

      <section className="space-y-3">
        <h2 className="font-heading text-lg font-bold">{t("home.classGlance")}</h2>
        {dash.isLoading ? <Loading /> : null}
        {k ? (
          <>
            <div className="flex gap-2">
              <StatChip label={t("home.assessed")} value={`${k.assessed}/${total}`} />
              <StatChip label={t("home.atGrade")} value={k.pct_at_grade_level === null ? "—" : `${k.pct_at_grade_level}%`} tone="good" />
              <StatChip label={t("home.unassessed")} value={k.unassessed} tone={k.unassessed ? "warn" : "default"} />
            </div>
            <div className="overflow-hidden rounded-2xl border bg-card p-4">
              <div className="flex h-5 w-full overflow-hidden rounded-full bg-muted" role="img" aria-label={t("dashboard.distribution")}>
                {ladder.map((lvl) =>
                  dist[lvl] ? (
                    <div
                      key={lvl}
                      style={{ width: `${(100 * dist[lvl]) / Math.max(1, k.assessed)}%`, backgroundColor: levelColor(lvl, colors) }}
                      title={`${lvl}: ${dist[lvl]}`}
                    />
                  ) : null,
                )}
              </div>
              <ul className="mt-3 grid grid-cols-3 gap-2 text-xs sm:grid-cols-6">
                {ladder.map((lvl) => (
                  <li key={lvl} className="flex items-center gap-1.5">
                    <LevelBadge level={lvl} size="sm" />
                    <span className="font-bold tabular-nums">{dist[lvl] ?? 0}</span>
                  </li>
                ))}
              </ul>
            </div>
          </>
        ) : null}
      </section>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="font-heading text-lg font-bold">{t("students.title")}</h2>
          <Button asChild variant="ghost" size="sm">
            <Link to={`/classes/${classroom.id}`}>
              {t("common.all")} <ArrowRightIcon />
            </Link>
          </Button>
        </div>
        {dash.data?.children?.length ? (
          <ul className="divide-y rounded-2xl border bg-card">
            {dash.data.children.slice(0, 8).map((c) => (
              <li key={c.id}>
                <Link to={`/students/${c.id}`} className="flex items-center gap-3 px-4 py-3 hover:bg-muted/50">
                  <span className="w-7 text-sm tabular-nums text-muted-foreground">{c.roll_no}</span>
                  <span className="min-w-0 flex-1 truncate font-semibold">{bi(c.name)}</span>
                  {c.level ? <LevelBadge level={c.level} size="sm" /> : <span className="text-xs text-muted-foreground">{t("students.notAssessed")}</span>}
                  <span className="hidden text-xs text-muted-foreground sm:block">{formatDate(c.date, uiLang)}</span>
                </Link>
              </li>
            ))}
          </ul>
        ) : dash.data ? (
          <EmptyState title={t("home.noRecent")} />
        ) : null}
      </section>
    </div>
  )
}
