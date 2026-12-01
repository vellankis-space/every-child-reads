import { ArrowLeftIcon, DownloadIcon, PrinterIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Link, useParams } from "react-router"

import { useSheet } from "@/api/hooks"
import { LevelBadge } from "@/components/LevelBadge"
import { ErrorState, Loading } from "@/components/States"
import { Button } from "@/components/ui/button"
import { pct, useBi } from "@/lib/i18n-helpers"

export function SheetPage() {
  const { t } = useTranslation()
  const bi = useBi()
  const { assessmentId } = useParams()
  const id = Number(assessmentId)
  const q = useSheet(Number.isFinite(id) ? id : null)

  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data) return null
  const s = q.data
  const steps = s.activity.steps[bi({ te: "te", en: "en" })] ?? s.activity.steps.en ?? []

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="no-print flex items-center gap-2">
        <Button asChild variant="ghost" size="icon" aria-label={t("common.back")}>
          <Link to={`/assessments/${id}`}>
            <ArrowLeftIcon />
          </Link>
        </Button>
        <h1 className="min-w-0 flex-1 font-heading text-xl font-extrabold sm:text-2xl">{t("sheet.title")}</h1>
        <Button variant="outline" size="icon" onClick={() => window.print()} aria-label="print">
          <PrinterIcon />
        </Button>
        <Button asChild className="max-sm:min-w-11 max-sm:px-3">
          <a href={`/api/assessments/${id}/sheet.pdf`} download aria-label={t("sheet.downloadPdf")}>
            <DownloadIcon /> <span className="max-sm:hidden">{t("sheet.downloadPdf")}</span>
          </a>
        </Button>
      </div>

      {/* Phones: no outer frame, so the passage and word lists get the full width. */}
      <article className="space-y-5 rounded-3xl bg-card sm:border sm:p-5 print:border-0 print:p-0 max-sm:bg-transparent">
        <header className="rounded-2xl bg-cream p-4">
          <div className="font-heading text-2xl font-extrabold">
            {s.title.te} · {s.title.en}
          </div>
          <div className="text-sm text-muted-foreground">
            {bi(s.child_name)} · {s.class_label} · {bi(s.school_name)} · {s.date}
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <LevelBadge level={s.level} size="lg" showEnglishLadder={s.lang === "en"} />
            <span className="text-sm">
              {s.stats.wcpm !== null ? `WCPM ${s.stats.wcpm} · ` : ""}
              {t("results.accuracy")} {pct(s.stats.accuracy)} · {s.stats.words_correct}/{s.stats.words_attempted} {t("common.words")}
            </span>
          </div>
        </header>

        <section>
          <h2 className="font-heading text-lg font-bold text-saffron">
            {s.group_label.te} · {s.group_label.en}
          </h2>
          <p className="font-semibold">
            {bi(s.activity.title)} ({s.activity.minutes} {t("common.minutes")})
          </p>
          <ul className="mt-1 list-disc space-y-1 pl-5 text-sm">
            {steps.map((st, i) => (
              <li key={i}>{st}</li>
            ))}
          </ul>
        </section>

        {s.error_words.length ? (
          <section>
            <h2 className="font-heading text-lg font-bold text-saffron">{bi(s.sections.error_words)}</h2>
            <p className="reading-surface mt-2 text-2xl break-words" lang={s.lang}>
              {s.error_words.map((w, i) => (
                <span key={i} className="mr-6 inline-block">
                  {w.expected}
                </span>
              ))}
            </p>
          </section>
        ) : null}

        {s.drills.length ? (
          <section className="space-y-3">
            <h2 className="font-heading text-lg font-bold text-saffron">{bi(s.sections.drills)}</h2>
            {s.drills.map((d) => (
              <div key={d.pattern_id}>
                <div className="font-semibold">{bi(d.label)}</div>
                <p className="font-telugu text-xl leading-loose break-words" lang={s.lang}>
                  {d.items.join("   ")}
                </p>
                {bi(d.tip) ? <p className="text-xs text-muted-foreground">{bi(d.tip)}</p> : null}
              </div>
            ))}
          </section>
        ) : null}

        <section>
          <h2 className="font-heading text-lg font-bold text-saffron">{bi(s.sections.reread)}</h2>
          <div className="font-semibold" lang={s.lang}>
            {s.reread_title}
          </div>
          <p className="reading-surface mt-2 text-xl" lang={s.lang}>
            {s.reread}
          </p>
        </section>

        <section className="rounded-2xl bg-secondary p-4 text-sm">
          <h2 className="font-heading text-lg font-bold text-secondary-foreground">{bi(s.sections.parent)}</h2>
          <p lang="te">{s.parent_note.te}</p>
          <p className="mt-1 text-muted-foreground">{s.parent_note.en}</p>
        </section>
      </article>
    </div>
  )
}
