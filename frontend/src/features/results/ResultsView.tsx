import confetti from "canvas-confetti"
import { ArrowDownIcon, ArrowUpIcon, FileTextIcon, PencilIcon, PlayIcon, ShieldCheckIcon } from "lucide-react"
import { motion, useReducedMotion } from "motion/react"
import { useEffect, useMemo, useRef, useState } from "react"
import { useTranslation } from "react-i18next"
import { Link } from "react-router"

import { useMeta, useOverride } from "@/api/hooks"
import { LevelBadge } from "@/components/LevelBadge"
import { MarkedPassage, MarkLegend } from "@/components/MarkedPassage"
import { StatChip } from "@/components/StatChip"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { Textarea } from "@/components/ui/textarea"
import { pct, useBi } from "@/lib/i18n-helpers"
import type { Assessment, Level, WordResult } from "@/lib/types"
import { cn } from "@/lib/utils"

export function ResultsView({ a }: { a: Assessment }) {
  const { t } = useTranslation()
  const bi = useBi()
  const reduce = useReducedMotion()
  const { data: meta } = useMeta()
  const r = a.result!
  const [selected, setSelected] = useState<WordResult | null>(null)
  const [overrideOpen, setOverrideOpen] = useState(false)
  const celebrated = useRef(false)

  useEffect(() => {
    if (r.improved && !reduce && !celebrated.current) {
      celebrated.current = true
      void confetti({ particleCount: 120, spread: 70, origin: { y: 0.3 }, colors: ["#F0702D", "#22C55E", "#14B8A6", "#F59E0B"] })
    }
  }, [r.improved, reduce])

  const activitySteps = r.activity.steps[bi({ te: "te", en: "en" })] ?? r.activity.steps.en ?? []
  const words = a.words ?? []
  const nextLevel = useMemo<Level | null>(() => {
    if (!meta || !r.suggestion) return null
    const i = meta.ladder.indexOf(a.level_attempted)
    const target = r.suggestion === "up" ? meta.ladder[i + 1] : meta.ladder[i - 1]
    return target && target !== "beginner" ? target : null
  }, [meta, r.suggestion, a.level_attempted])

  const attemptedLabel = meta ? (a.lang === "en" ? meta.levels[a.level_attempted]?.label_en_ladder : bi(meta.levels[a.level_attempted]?.label)) : a.level_attempted
  const coverage = (r.quality as { coverage?: number } | undefined)?.coverage

  return (
    <div className="space-y-6">
      {/* Level card */}
      <motion.section
        initial={reduce ? false : { scale: 0.92, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        transition={{ type: "spring", stiffness: 260, damping: 18, delay: reduce ? 0 : 0.3 }}
        className="rounded-3xl border bg-card p-5 text-center shadow-sm"
      >
        <div className="text-xs font-bold uppercase tracking-wide text-muted-foreground">{t("results.level")}</div>
        <div className="mt-2 flex justify-center">
          <LevelBadge level={r.final_level} size="xl" showEnglishLadder={a.lang === "en"} />
        </div>
        <div className="mt-2 text-sm text-muted-foreground">
          {t("results.group")}: <span className="font-semibold text-foreground">{bi(r.group_label)}</span>
        </div>
        {r.teacher_override_level ? (
          <div className="mt-1 inline-flex items-center gap-1 text-xs text-saffron">
            <ShieldCheckIcon className="size-3.5" /> {t("results.overridden")}
          </div>
        ) : null}
        {r.improved && r.previous_level && r.passed ? (
          <div className="mt-2 inline-block rounded-full bg-mark-read/10 px-3 py-1 text-sm font-bold text-mark-read">
            {t("results.levelUp", { from: bi(meta?.levels[r.previous_level]?.label) })}
          </div>
        ) : null}
        <div className={cn("mt-3 text-sm font-semibold", r.passed ? "text-mark-read" : "text-mark-substituted")}>
          {t(r.passed ? "results.passed" : "results.notPassed", { level: attemptedLabel })}
        </div>
        {typeof coverage === "number" && coverage < 0.8 && a.audio_duration_s !== null && a.audio_duration_s < 59 ? (
          <div className="mt-1 text-xs text-muted-foreground">{t("results.stoppedEarly", { pct: Math.round(coverage * 100) })}</div>
        ) : null}
        <button type="button" onClick={() => setOverrideOpen(true)} className="mt-2 inline-flex min-h-11 items-center gap-1 rounded-full px-3 text-xs font-semibold text-muted-foreground underline-offset-4 hover:underline">
          <PencilIcon className="size-3.5" /> {t("results.override")}
        </button>
      </motion.section>

      {/* Stats */}
      <div className={cn("grid gap-2", a.mode === "oral_reading" ? "grid-cols-2 min-[340px]:grid-cols-3" : "grid-cols-2")}>
        {a.mode === "oral_reading" ? <StatChip label={t("results.wcpm")} value={r.wcpm ?? "—"} /> : null}
        <StatChip label={t("results.accuracy")} value={pct(r.accuracy)} />
        <StatChip className={a.mode === "oral_reading" ? "col-span-2 min-[340px]:col-span-1" : undefined} label={t("results.wordsRead")} value={`${r.words_correct}/${r.words_attempted}`} sub={t("results.attempted")} />
      </div>
      {r.latencies?.total ? (
        <p className="text-center text-xs text-muted-foreground">{t("common.scoredIn", { seconds: r.latencies.total })}</p>
      ) : null}

      {/* Words */}
      {words.length ? (
        <section className="space-y-2">
          <h2 className="font-heading text-lg font-bold">{t("results.wordsTitle")}</h2>
          <p className="text-xs text-muted-foreground">{t("results.tapWord")}</p>
          <MarkedPassage words={words} lang={a.lang} mode={a.mode} sentences={a.passage?.sentences} selected={selected?.index ?? null} onSelect={setSelected} />
          <MarkLegend t={t} />
          <p className="text-[11px] text-muted-foreground">{t("results.uncertainNote")}</p>
        </section>
      ) : null}

      {/* Patterns */}
      <section className="space-y-2">
        <h2 className="font-heading text-lg font-bold">{t("results.patterns")}</h2>
        {r.patterns.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("results.noPatterns")}</p>
        ) : (
          <ul className="space-y-2">
            {r.patterns.map((p) => (
              <li key={p.id} className="rounded-2xl border bg-card p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{bi(p.label)}</span>
                  <span className="rounded-full bg-secondary px-2 py-0.5 text-xs font-bold text-secondary-foreground">{t("results.times", { count: p.count })}</span>
                </div>
                <p className="mt-1 text-sm text-muted-foreground">{bi(p.tip)}</p>
                <p className="mt-1 font-telugu text-sm break-words" lang={a.lang}>
                  {p.examples.map((e) => `${e.expected} → ${e.heard}`).join("   ")}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Tomorrow */}
      <section className="rounded-3xl bg-secondary p-4">
        <h2 className="font-heading text-lg font-bold text-secondary-foreground">{t("results.tomorrow")}</h2>
        <p className="font-semibold">
          {bi(r.activity.title)} · {r.activity.minutes} {t("common.minutes")}
        </p>
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm">
          {activitySteps.map((s, i) => (
            <li key={i}>{s}</li>
          ))}
        </ol>
      </section>

      {/* Actions */}
      <div className="grid gap-2 sm:grid-cols-2">
        <Button asChild size="lg" className="h-12 rounded-xl text-base">
          <Link to={`/assessments/${a.id}/sheet`}>
            <FileTextIcon /> {t("results.practiceSheet")}
          </Link>
        </Button>
        {nextLevel && a.next_passage_id && a.student ? (
          <Button asChild variant="outline" size="lg" className="h-12 rounded-xl text-base">
            <Link to={`/assess/new?student=${a.student.id}&lang=${a.lang}&passage=${a.next_passage_id}&parent=${a.id}`}>
              {r.suggestion === "up" ? <ArrowUpIcon /> : <ArrowDownIcon />} {r.suggestion === "up" ? t("results.tryUp") : t("results.tryDown")}
            </Link>
          </Button>
        ) : a.student ? (
          <Button asChild variant="outline" size="lg" className="h-12 rounded-xl text-base">
            <Link to={`/assess/new?student=${a.student.id}`}>{t("results.newAssessment")}</Link>
          </Button>
        ) : null}
      </div>

      <WordSheet a={a} word={selected} onClose={() => setSelected(null)} />
      <OverrideDialog a={a} open={overrideOpen} onOpenChange={setOverrideOpen} />
    </div>
  )
}

function WordSheet({ a, word, onClose }: { a: Assessment; word: WordResult | null; onClose: () => void }) {
  const { t } = useTranslation()
  const audioRef = useRef<HTMLAudioElement>(null)
  const canPlay = !!word && a.audio_available && word.start !== null
  return (
    <Sheet open={!!word} onOpenChange={(o) => !o && onClose()}>
      <SheetContent side="bottom" className="rounded-t-3xl">
        {word ? (
          <>
            <SheetHeader>
              <SheetTitle className="font-telugu text-3xl" lang={a.lang}>
                {word.expected}
              </SheetTitle>
              <SheetDescription>{t(`results.legend.${word.mark}`)}</SheetDescription>
            </SheetHeader>
            <div className="grid grid-cols-2 gap-3 px-4 pb-6">
              <div className="min-w-0 rounded-2xl bg-muted p-3">
                <div className="text-xs font-semibold uppercase text-muted-foreground">{t("results.expected")}</div>
                <div className="font-telugu text-2xl break-words" lang={a.lang}>
                  {word.expected}
                </div>
              </div>
              <div className="min-w-0 rounded-2xl bg-muted p-3">
                <div className="text-xs font-semibold uppercase text-muted-foreground">{t("results.heard")}</div>
                <div className="font-telugu text-2xl break-words" lang={a.lang}>
                  {word.heard ?? "—"}
                </div>
              </div>
              {canPlay ? (
                <div className="col-span-2">
                  <audio ref={audioRef} src={`/api/assessments/${a.id}/snippet?index=${word.index}`} preload="none" />
                  <Button className="w-full" variant="outline" onClick={() => void audioRef.current?.play()}>
                    <PlayIcon /> {t("results.play")}
                  </Button>
                </div>
              ) : null}
              {Array.isArray(word.detail.events) && word.detail.events.length ? (
                <div className="col-span-2 flex flex-wrap gap-1.5">
                  {(word.detail.events as string[]).map((e) => (
                    <span key={e} className="rounded-full bg-muted px-2.5 py-1 text-xs font-semibold text-muted-foreground">
                      {t(`results.events.${e}`, { defaultValue: e })}
                    </span>
                  ))}
                </div>
              ) : null}
              {word.score !== null ? (
                <p className="col-span-2 text-xs text-muted-foreground">
                  {t("results.match")} {Math.round((word.score ?? 0) * 100)}%
                  {typeof word.detail.sim === "number" ? ` · ASR ${Math.round((word.detail.sim as number) * 100)}%` : ""}
                </p>
              ) : null}
            </div>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  )
}

function OverrideDialog({ a, open, onOpenChange }: { a: Assessment; open: boolean; onOpenChange: (o: boolean) => void }) {
  const { t } = useTranslation()
  const { data: meta } = useMeta()
  const override = useOverride(a.id)
  const [level, setLevel] = useState<Level>(a.result!.final_level)
  const [reason, setReason] = useState("")
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("results.override")}</DialogTitle>
          <DialogDescription>{t("results.overrideHint")}</DialogDescription>
        </DialogHeader>
        <div className="flex flex-wrap gap-2" role="radiogroup">
          {meta?.ladder.map((l) => (
            <button key={l} type="button" role="radio" aria-checked={level === l} onClick={() => setLevel(l)} className={cn("rounded-full border-2 p-0.5", level === l ? "border-foreground" : "border-transparent opacity-70")}>
              <LevelBadge level={l} showEnglishLadder={a.lang === "en"} />
            </button>
          ))}
        </div>
        <div className="space-y-1">
          <Label htmlFor="override-reason">{t("results.overrideReason")}</Label>
          <Textarea id="override-reason" value={reason} onChange={(e) => setReason(e.target.value)} rows={2} />
        </div>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button disabled={override.isPending} onClick={() => override.mutate({ level, reason }, { onSuccess: () => onOpenChange(false) })}>
            {t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
