import { useQueryClient } from "@tanstack/react-query"
import { ArrowLeftIcon } from "lucide-react"
import { useEffect, useMemo, useState } from "react"
import { useTranslation } from "react-i18next"
import { useNavigate, useSearchParams } from "react-router"
import { toast } from "sonner"

import { keys, useCreateAssessment, useMeta, usePassage, useStudent, useSuggest } from "@/api/hooks"
import { ChunkyButton } from "@/components/ChunkyButton"
import { ErrorState, Loading } from "@/components/States"
import { Button } from "@/components/ui/button"
import { ReadingStep, SubmitBar, type Recording } from "@/features/assess/ReadingStep"
import { ConsentStep, ItemCheckStep, LanguageStep, PassageStep, StepHeader, type ItemMark } from "@/features/assess/steps"
import { api, ApiError } from "@/lib/api"
import { useBi } from "@/lib/i18n-helpers"
import type { Assessment, Lang, Level, Passage } from "@/lib/types"

type Step = "language" | "passage" | "consent" | "reading"

export function AssessNewPage() {
  const { t } = useTranslation()
  const bi = useBi()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const studentId = Number(params.get("student"))
  const qc = useQueryClient()
  const presetLang = params.get("lang") as Lang | null
  const presetPassage = params.get("passage") ? Number(params.get("passage")) : null
  const parentId = params.get("parent") ? Number(params.get("parent")) : null

  const meta = useMeta()
  const student = useStudent(Number.isFinite(studentId) && studentId > 0 ? studentId : null)
  const [lang, setLang] = useState<Lang | null>(presetLang === "te" || presetLang === "en" ? presetLang : null)
  const [step, setStep] = useState<Step>(lang ? "passage" : "language")
  const [level, setLevel] = useState<Level | null>(null)
  const [passage, setPassage] = useState<Passage | null>(null)
  const [consent, setConsent] = useState(false)
  const [research, setResearch] = useState(false)
  const [recording, setRecording] = useState<Recording | null>(null)
  const [marks, setMarks] = useState<ItemMark[]>([])
  const [busy, setBusy] = useState(false)

  const suggest = useSuggest(student.data ? studentId : null, lang)
  const preset = usePassage(presetPassage)
  const create = useCreateAssessment()

  // Default level from the protocol suggestion / preset passage
  useEffect(() => {
    if (preset.data && !passage) {
      setPassage(preset.data)
      setLevel(preset.data.level)
      setLang(preset.data.lang)
      setStep("consent")
    }
  }, [preset.data, passage])
  useEffect(() => {
    if (suggest.data && !level && !presetPassage) setLevel(suggest.data.level)
  }, [suggest.data, level, presetPassage])
  useEffect(() => {
    if (passage) setMarks(passage.items.map(() => "skipped"))
  }, [passage])

  const steps: Step[] = useMemo(() => (presetLang || presetPassage ? ["passage", "consent", "reading"] : ["language", "passage", "consent", "reading"]), [presetLang, presetPassage])
  const stepIndex = steps.indexOf(step) + 1
  const maxSeconds = meta.data?.protocol.recording.max_seconds ?? 60

  if (!Number.isFinite(studentId) || studentId <= 0) return <ErrorState error={new Error("student missing")} />
  if (student.isLoading || meta.isLoading) return <Loading />
  if (student.error) return <ErrorState error={student.error} onRetry={() => void student.refetch()} />
  if (!student.data || !meta.data) return null

  const goBack = () => {
    const i = steps.indexOf(step)
    if (i <= 0) navigate(-1)
    else setStep(steps[i - 1])
  }

  const titles: Record<Step, string> = {
    language: t("assess.chooseLanguage"),
    passage: t("assess.choosePassage"),
    consent: t("assess.consentTitle"),
    reading: passage?.mode === "item_check" ? t("assess.itemTitle") : t("assess.readingTitle"),
  }

  async function submit() {
    if (!passage || !lang) return
    setBusy(true)
    try {
      const form = new FormData()
      form.set("student_id", String(studentId))
      form.set("passage_id", String(passage.id))
      form.set("lang", lang)
      form.set("consent", String(consent))
      form.set("research_consent", String(research))
      if (parentId) form.set("parent_assessment_id", String(parentId))
      if (passage.mode !== "item_check") {
        if (!recording) return
        form.set("audio", recording.blob, recording.source === "upload" ? "upload.wav" : "reading.wav")
      }
      const created = await create.mutateAsync(form)
      if (passage.mode === "item_check") {
        const done = await api.post<Assessment>(`/api/assessments/${created.id}/items`, { marks })
        // The create call cached the *draft*; replace it so the result page shows the outcome.
        qc.setQueryData(keys.assessment(done.id), done)
        void qc.invalidateQueries({ queryKey: keys.student(studentId) })
        navigate(`/assessments/${done.id}`, { replace: true })
      } else {
        navigate(`/assessments/${created.id}`, { replace: true })
      }
    } catch (err) {
      const reason = err instanceof ApiError && typeof err.detail === "object" && err.detail ? (err.detail as { reason?: string }).reason : undefined
      if (reason === "silence") toast.error(t("assess.tooQuiet"))
      else if (reason === "too_short") toast.error(t("assess.tooShort"))
      else toast.error(err instanceof ApiError && typeof err.detail === "string" ? err.detail : t("errors.generic"))
      setRecording(null)
    } finally {
      setBusy(false)
    }
  }

  const canNext =
    (step === "language" && !!lang) ||
    (step === "passage" && !!passage) ||
    (step === "consent" && consent)

  return (
    <div className="mx-auto flex min-h-dvh max-w-2xl flex-col gap-5 pb-4 short:gap-2 short:pb-0">
      <div className="flex items-center gap-2 pt-1 short:pt-0">
        <Button variant="ghost" size="icon" aria-label={t("common.back")} onClick={goBack}>
          <ArrowLeftIcon />
        </Button>
        <div className="min-w-0 flex-1 text-sm text-muted-foreground">
          <span className="font-semibold text-foreground">{bi(student.data.student.name)}</span> · {student.data.student.classroom?.label}
        </div>
        <span className="shrink-0 whitespace-nowrap text-xs text-muted-foreground">{t("assess.step", { n: stepIndex, total: steps.length })}</span>
      </div>
      <StepHeader n={stepIndex} total={steps.length} title={titles[step]} />

      <div className="flex-1">
        {step === "language" ? <LanguageStep value={lang} onChange={(l) => { setLang(l); setLevel(null); setPassage(null) }} /> : null}
        {step === "passage" && lang && level ? (
          <PassageStep
            lang={lang}
            meta={meta.data}
            suggestion={suggest.data}
            level={level}
            onLevel={(l) => { setLevel(l); setPassage(null) }}
            passageId={passage?.id ?? null}
            onPassage={setPassage}
          />
        ) : step === "passage" ? (
          <Loading />
        ) : null}
        {step === "consent" ? <ConsentStep consent={consent} research={research} onConsent={setConsent} onResearch={setResearch} days={7} /> : null}
        {step === "reading" && passage && lang ? (
          passage.mode === "item_check" ? (
            <ItemCheckStep items={passage.items} marks={marks} lang={lang} onMark={(i, m) => setMarks((ms) => ms.map((x, k) => (k === i ? m : x)))} />
          ) : (
            <ReadingStep
              passage={passage}
              lang={lang}
              maxSeconds={maxSeconds}
              recording={recording}
              onRecording={setRecording}
              submit={{ pending: busy || create.isPending, label: busy ? t("assess.submitting") : t("assess.submit"), onClick: () => void submit() }}
            />
          )
        ) : null}
      </div>

      {step !== "reading" ? (
        <div className="sticky bottom-0 -mx-4 border-t bg-background/95 px-4 pt-3 pb-[calc(env(safe-area-inset-bottom)+12px)] backdrop-blur">
          <ChunkyButton disabled={!canNext} onClick={() => setStep(steps[steps.indexOf(step) + 1])}>
            {t("common.next")}
          </ChunkyButton>
        </div>
      ) : passage?.mode === "item_check" ? (
        <SubmitBar
          disabled={marks.every((m) => m === "skipped")}
          pending={busy || create.isPending}
          label={busy ? t("assess.submitting") : t("assess.finishItems")}
          onClick={() => void submit()}
        />
      ) : null}
    </div>
  )
}
