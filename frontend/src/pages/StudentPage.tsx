import { ArrowLeftIcon, MicIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Link, useParams } from "react-router"

import { useStudent } from "@/api/hooks"
import { LevelBadge } from "@/components/LevelBadge"
import { EmptyState, ErrorState, Loading } from "@/components/States"
import { Button } from "@/components/ui/button"
import { formatDate, pct, useBi, useUiLang } from "@/lib/i18n-helpers"
import type { Lang } from "@/lib/types"

export function StudentPage() {
  const { t } = useTranslation()
  const bi = useBi()
  const uiLang = useUiLang()
  const { studentId } = useParams()
  const id = Number(studentId)
  const q = useStudent(Number.isFinite(id) ? id : null)

  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data) return null
  const { student, history, suggested } = q.data

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2">
        <Button asChild variant="ghost" size="icon" aria-label={t("common.back")}>
          <Link to={`/classes/${student.classroom_id}`}>
            <ArrowLeftIcon />
          </Link>
        </Button>
        <div className="min-w-0 flex-1">
          {/* No `truncate`: its overflow:hidden cuts off Telugu vowel signs in the Baloo heading font. */}
          <h1 className="font-heading text-2xl font-extrabold break-words">{bi(student.name)}</h1>
          <p className="text-sm text-muted-foreground">
            {student.classroom?.label} · {t("students.roll")} {student.roll_no} · {bi(student.classroom?.school?.name)}
          </p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {(["te", "en"] as Lang[]).map((lang) => {
          const latest = student.latest[lang]
          const sug = suggested[lang]
          return (
            <div key={lang} className="rounded-2xl border bg-card p-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="font-heading text-lg font-bold">{lang === "te" ? t("common.telugu") : t("common.english")}</span>
                {latest ? <LevelBadge level={latest.level} showEnglishLadder={lang === "en"} /> : <span className="text-xs text-muted-foreground">{t("students.notAssessed")}</span>}
              </div>
              {latest ? (
                <p className="text-sm text-muted-foreground">
                  WCPM {latest.wcpm ?? "—"} · {pct(latest.accuracy)} · {formatDate(latest.date, uiLang)}
                </p>
              ) : null}
              <p className="mt-1 text-xs text-muted-foreground">
                {t("students.suggested")}: <LevelBadge level={sug.level} size="sm" showEnglishLadder={lang === "en"} />{" "}
                <span>({sug.reason === "history" ? t("assess.becauseHistory") : t("assess.becauseGrade")})</span>
              </p>
              <Button asChild className="mt-3 h-11 w-full rounded-xl">
                <Link to={`/assess/new?student=${student.id}&lang=${lang}`}>
                  <MicIcon /> {t("students.assess")}
                </Link>
              </Button>
            </div>
          )
        })}
      </div>

      <section className="space-y-2">
        <h2 className="font-heading text-lg font-bold">{t("students.history")}</h2>
        {history.length === 0 ? <EmptyState title={t("home.noRecent")} /> : null}
        <ul className="divide-y rounded-2xl border bg-card">
          {history.map((a) => (
            <li key={a.id}>
              <Link to={`/assessments/${a.id}`} className="flex items-center gap-3 px-4 py-3 hover:bg-muted/50">
                <span className="w-8 rounded-md bg-muted text-center text-xs font-bold uppercase leading-6">{a.lang}</span>
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-2 block font-semibold leading-snug">{a.passage?.title}</span>
                  <span className="block text-xs text-muted-foreground">
                    {formatDate(a.created_at, uiLang)} · {a.status === "done" ? `${a.result?.wcpm ?? "—"} WCPM · ${pct(a.result?.accuracy)}` : t(`progress.${a.status}`)}
                  </span>
                </span>
                {a.result ? <LevelBadge level={a.result.final_level} size="sm" showEnglishLadder={a.lang === "en"} /> : null}
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
