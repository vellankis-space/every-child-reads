import { ArrowLeftIcon, CheckIcon, Loader2Icon, RotateCcwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Link, useParams } from "react-router"

import { useAssessment } from "@/api/hooks"
import { ChunkyButton } from "@/components/ChunkyButton"
import { ErrorState, Loading } from "@/components/States"
import { Button } from "@/components/ui/button"
import { ResultsView } from "@/features/results/ResultsView"
import { useBi } from "@/lib/i18n-helpers"
import type { AssessmentStatus } from "@/lib/types"
import { cn } from "@/lib/utils"

const STAGES: AssessmentStatus[] = ["queued", "transcribing", "aligning", "scoring", "done"]

export function AssessmentPage() {
  const { t } = useTranslation()
  const bi = useBi()
  const { assessmentId } = useParams()
  const id = Number(assessmentId)
  const q = useAssessment(Number.isFinite(id) ? id : null)

  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data) return null
  const a = q.data
  const student = a.student

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div className="flex items-center gap-2">
        <Button asChild variant="ghost" size="icon" aria-label={t("common.back")}>
          <Link to={student ? `/students/${student.id}` : "/"}>
            <ArrowLeftIcon />
          </Link>
        </Button>
        <div className="min-w-0 flex-1">
          <h1 className="font-heading text-2xl font-extrabold break-words">{t("results.title")}</h1>
          <p className="line-clamp-2 text-sm text-muted-foreground">
            {bi(student?.name)} · {a.passage?.title} · {a.lang === "te" ? t("common.telugu") : t("common.english")}
          </p>
        </div>
      </div>

      {a.status === "done" && a.result ? <ResultsView a={a} /> : null}

      {STAGES.includes(a.status) && a.status !== "done" ? (
        <section className="rounded-3xl border bg-card p-6" aria-live="polite">
          <ol className="space-y-3">
            {STAGES.filter((s) => s !== "done").map((s) => {
              const cur = STAGES.indexOf(a.status)
              const idx = STAGES.indexOf(s)
              const state = idx < cur ? "done" : idx === cur ? "active" : "todo"
              return (
                <li key={s} className={cn("flex items-center gap-3", state === "todo" && "opacity-40")}>
                  <span className={cn("flex size-8 items-center justify-center rounded-full", state === "done" ? "bg-mark-read text-white" : state === "active" ? "bg-saffron text-white" : "bg-muted")}>
                    {state === "done" ? <CheckIcon className="size-4" /> : state === "active" ? <Loader2Icon className="size-4 animate-spin" /> : null}
                  </span>
                  <span className={cn("font-semibold", state === "active" && "text-saffron")}>{t(`progress.${s}`)}</span>
                </li>
              )
            })}
          </ol>
          <p className="mt-4 text-center text-xs text-muted-foreground">{t("common.onDevice")}</p>
        </section>
      ) : null}

      {a.status === "needs_rerecord" || a.status === "failed" ? (
        <section className="space-y-4 rounded-3xl border border-destructive/30 bg-destructive/5 p-6 text-center" role="alert">
          <h2 className="font-heading text-xl font-bold">{t(`progress.${a.status}`)}</h2>
          <p className="text-sm text-muted-foreground">
            {a.status === "needs_rerecord" ? t(`progress.reason.${a.error ?? "low_confidence"}`, { defaultValue: a.error ?? "" }) : a.error}
          </p>
          {student && a.passage ? (
            <Link to={`/assess/new?student=${student.id}&lang=${a.lang}&passage=${a.passage.id}`} className="btn-chunky no-underline">
              <RotateCcwIcon className="mr-2 size-5" /> {t("progress.rerecord")}
            </Link>
          ) : (
            <ChunkyButton onClick={() => void q.refetch()}>{t("common.retry")}</ChunkyButton>
          )}
        </section>
      ) : null}

      {a.status === "draft" ? (
        <section className="rounded-3xl border p-6 text-center">
          <p className="text-sm text-muted-foreground">{t("assess.itemHint")}</p>
          {student && a.passage ? (
            <Link to={`/assess/new?student=${student.id}&lang=${a.lang}&passage=${a.passage.id}`} className="btn-chunky mt-4 no-underline">
              {t("common.continue")}
            </Link>
          ) : null}
        </section>
      ) : null}
    </div>
  )
}
