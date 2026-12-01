import { CheckIcon, Loader2Icon, MicIcon, MinusIcon, PlayIcon, SquareIcon, XIcon } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { useTranslation } from "react-i18next"

import { recorderSupport, WavRecorder } from "@/audio/recorder"
import { LevelMeter } from "@/components/RecordRing"
import { OrderBadge } from "@/components/ReadingItems"
import { Button } from "@/components/ui/button"

import { usePassages } from "@/api/hooks"
import { DifficultyBadge, DifficultyBars, useDifficultyLabel } from "@/components/DifficultyBadge"
import { LevelBadge } from "@/components/LevelBadge"
import { Loading } from "@/components/States"
import { Checkbox } from "@/components/ui/checkbox"
import { useBi } from "@/lib/i18n-helpers"
import { DIFFICULTIES, type ContentMeta, type Difficulty, type Lang, type Level, type Passage, type Suggestion, type WordResult } from "@/lib/types"
import { cn } from "@/lib/utils"

export function StepHeader({ n, total, title }: { n: number; total: number; title: string }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-3 short:space-y-0">
      <div className="flex gap-1.5" aria-label={t("assess.step", { n, total })}>
        {Array.from({ length: total }).map((_, i) => (
          <span key={i} className={cn("h-1.5 flex-1 rounded-full", i < n ? "bg-saffron" : "bg-border")} />
        ))}
      </div>
      {/* Telugu vowel signs rise well above the line box in Baloo; give them room. Hidden on short (landscape) screens. */}
      <h1 className="pt-1 font-heading text-2xl leading-snug font-extrabold short:sr-only">{title}</h1>
    </div>
  )
}

export function LanguageStep({ value, onChange }: { value: Lang | null; onChange: (l: Lang) => void }) {
  const { t } = useTranslation()
  return (
    <div className="grid grid-cols-2 gap-3">
      {(["te", "en"] as Lang[]).map((l) => (
        <button
          key={l}
          type="button"
          onClick={() => onChange(l)}
          aria-pressed={value === l}
          className={cn(
            "flex min-h-32 flex-col items-center justify-center gap-2 rounded-3xl border-2 bg-card p-3 transition sm:p-4",
            value === l ? "border-saffron bg-secondary shadow" : "border-border hover:border-saffron/50",
          )}
        >
          <span className="font-heading text-2xl font-extrabold min-[360px]:text-3xl sm:text-4xl" lang={l}>
            {l === "te" ? "తెలుగు" : "English"}
          </span>
          <span className="text-sm text-muted-foreground">{l === "te" ? t("common.telugu") : t("common.english")}</span>
        </button>
      ))}
    </div>
  )
}

export function PassageStep({
  lang,
  meta,
  suggestion,
  level,
  onLevel,
  difficulty,
  onDifficulty,
  passageId,
  onPassage,
}: {
  lang: Lang
  meta: ContentMeta
  suggestion: Suggestion | undefined
  level: Level
  onLevel: (l: Level) => void
  /** "all" shows every passage at the level. */
  difficulty: Difficulty | "all"
  onDifficulty: (d: Difficulty | "all") => void
  passageId: number | null
  onPassage: (p: Passage) => void
}) {
  const { t } = useTranslation()
  const bi = useBi()
  const difficultyLabel = useDifficultyLabel()
  const list = usePassages({ lang, level, difficulty: difficulty === "all" ? undefined : difficulty })
  const levels = meta.ladder.filter((l) => l !== "beginner")
  const chip = (active: boolean) =>
    cn(
      "inline-flex min-h-11 items-center justify-center gap-1.5 rounded-full border-2 bg-card px-2 text-sm font-semibold whitespace-nowrap transition",
      active ? "border-foreground text-foreground" : "border-border text-muted-foreground hover:border-saffron/50",
    )
  return (
    <div className="space-y-4">
      {suggestion ? (
        <p className="text-sm text-muted-foreground">
          {t("assess.suggestedLevel")}: <LevelBadge level={suggestion.level} size="sm" showEnglishLadder={lang === "en"} />{" "}
          ({suggestion.reason === "history" ? t("assess.becauseHistory") : t("assess.becauseGrade")})
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("passages.level")}>
        {levels.map((l) => (
          <button
            key={l}
            type="button"
            role="radio"
            aria-checked={level === l}
            onClick={() => onLevel(l)}
            className={cn("inline-flex min-h-11 items-center rounded-full border-2 p-0.5 transition", level === l ? "border-foreground" : "border-transparent opacity-70")}
          >
            <LevelBadge level={l} showEnglishLadder={lang === "en"} />
          </button>
        ))}
      </div>
      <div className="space-y-2">
        <p className="text-sm leading-relaxed font-semibold text-muted-foreground">{t("assess.difficulty")}</p>
        <div className="grid grid-cols-4 gap-1.5" role="radiogroup" aria-label={t("assess.difficulty")}>
          <button type="button" role="radio" aria-checked={difficulty === "all"} onClick={() => onDifficulty("all")} className={chip(difficulty === "all")}>
            {t("assess.anyDifficulty")}
          </button>
          {DIFFICULTIES.map((d) => (
            <button key={d} type="button" role="radio" aria-checked={difficulty === d} onClick={() => onDifficulty(d)} className={chip(difficulty === d)} data-difficulty={d}>
              <DifficultyBars difficulty={d} />
              {difficultyLabel(d)}
            </button>
          ))}
        </div>
      </div>
      {list.isLoading ? <Loading /> : null}
      {list.data && list.data.length === 0 ? (
        <p className="rounded-2xl border border-dashed p-4 text-sm text-muted-foreground">{t("assess.noPassageAtDifficulty")}</p>
      ) : null}
      <ul className="space-y-2">
        {list.data?.map((p) => (
          <li key={p.id}>
            <button
              type="button"
              onClick={() => onPassage(p)}
              aria-pressed={passageId === p.id}
              className={cn(
                "w-full rounded-2xl border-2 bg-card p-4 text-left transition",
                passageId === p.id ? "border-saffron bg-secondary" : "border-border hover:border-saffron/50",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-heading text-lg font-bold" lang={lang}>
                  {p.title}
                </span>
                <span className="flex shrink-0 items-center gap-2">
                  <DifficultyBadge difficulty={p.difficulty} />
                  <span className="text-xs text-muted-foreground">{t("passages.wordCount", { count: p.word_count })}</span>
                </span>
              </div>
              <p className="mt-1 line-clamp-2 text-sm text-muted-foreground" lang={lang}>
                {p.mode === "oral_reading" ? p.text : p.items.join(" · ")}
              </p>
              {p.status === "seed" ? <p className="mt-1 text-[11px] text-level-word">{t("passages.reviewNote")}</p> : null}
            </button>
          </li>
        ))}
      </ul>
      <p className="sr-only">{bi(meta.levels[level]?.description)}</p>
    </div>
  )
}

export function ConsentStep({
  consent,
  research,
  onConsent,
  onResearch,
  days,
}: {
  consent: boolean
  research: boolean
  onConsent: (v: boolean) => void
  onResearch: (v: boolean) => void
  days: number
}) {
  const { t } = useTranslation()
  return (
    <div className="space-y-4">
      <label className="flex cursor-pointer items-start gap-3 rounded-2xl border bg-card p-4">
        <Checkbox checked={consent} onCheckedChange={(v) => onConsent(v === true)} className="mt-1 size-6" aria-label={t("assess.consentTitle")} />
        <span className="text-base leading-relaxed">{t("assess.consentText", { days })}</span>
      </label>
      <label className="flex cursor-pointer items-start gap-3 rounded-2xl border bg-card p-4">
        <Checkbox checked={research} onCheckedChange={(v) => onResearch(v === true)} className="mt-1 size-6" aria-label={t("assess.researchConsent")} />
        <span className="text-sm leading-relaxed text-muted-foreground">{t("assess.researchConsent")}</span>
      </label>
    </div>
  )
}

export type ItemMark = "correct" | "incorrect" | "skipped" | "unmarked"

/** Model suggestion for one letter (from the spoken letter check). */
export interface ItemSuggestion {
  mark: ItemMark
  uncertain: boolean
  heard: string | null
  playable: boolean
}

export function suggestionsFrom(words: WordResult[] | undefined): ItemSuggestion[] | null {
  if (!words?.length) return null
  const map: Record<string, ItemMark> = { read: "correct", mispronounced: "incorrect", skipped: "skipped" }
  return [...words]
    .sort((a, b) => a.index - b.index)
    .map((w) => ({
      mark: map[w.mark] ?? "unmarked",
      uncertain: w.mark === "uncertain",
      heard: w.heard,
      playable: w.start !== null,
    }))
}

export function ItemCheckStep({
  items,
  marks,
  onMark,
  lang,
  suggestions,
  assessmentId,
  recorder,
}: {
  items: string[]
  marks: ItemMark[]
  onMark: (i: number, m: ItemMark) => void
  lang: Lang
  suggestions?: ItemSuggestion[] | null
  assessmentId?: number | null
  /** Optional recorder panel (record the child reading the grid -> AI pre-fill). */
  recorder?: React.ReactNode
}) {
  const { t } = useTranslation()
  const audioRef = useRef<HTMLAudioElement>(null)
  const play = (i: number) => {
    const el = audioRef.current
    if (!el || !assessmentId) return
    el.src = `/api/assessments/${assessmentId}/snippet?index=${i}`
    void el.play()
  }
  return (
    <div className="space-y-3">
      {recorder}
      <p className="text-sm text-muted-foreground">{suggestions ? t("assess.itemHintSuggested") : t("assess.itemHint")}</p>
      <audio ref={audioRef} preload="none" className="hidden" />
      <ol className="space-y-2">
        {items.map((item, i) => {
          const sug = suggestions?.[i]
          return (
            <li
              key={i}
              className={cn(
                "flex items-center gap-2 rounded-2xl border bg-card p-2 pl-2 sm:gap-3 sm:pl-3",
                sug?.uncertain && marks[i] === "unmarked" && "border-amber-400 ring-2 ring-amber-300/60",
              )}
            >
              <OrderBadge n={i + 1} />
              <span className="min-w-0 flex-1 font-telugu text-2xl font-bold break-words min-[360px]:text-4xl" lang={lang}>
                {item}
                {sug?.uncertain ? <span className="ml-2 align-middle font-sans text-xs font-semibold text-amber-600">{t("assess.checkThis")}</span> : null}
                {sug?.heard && sug.mark === "incorrect" ? (
                  <span className="ml-2 align-middle font-sans text-xs text-muted-foreground">
                    {t("results.heard")}: <span className="font-telugu">{sug.heard}</span>
                  </span>
                ) : null}
              </span>
              {sug?.playable && assessmentId ? (
                <button
                  type="button"
                  onClick={() => play(i)}
                  aria-label={`${t("results.play")} ${item}`}
                  className="flex size-11 shrink-0 items-center justify-center rounded-xl text-muted-foreground hover:bg-muted"
                >
                  <PlayIcon className="size-5" />
                </button>
              ) : null}
              <div className="flex shrink-0 gap-1" role="radiogroup" aria-label={item}>
                {(
                  [
                    ["correct", CheckIcon, "bg-mark-read", t("assess.correct")],
                    ["incorrect", XIcon, "bg-mark-substituted", t("assess.incorrect")],
                    ["skipped", MinusIcon, "bg-mark-skipped", t("assess.skipped")],
                  ] as const
                ).map(([m, Icon, color, label]) => (
                  <button
                    key={m}
                    type="button"
                    role="radio"
                    aria-checked={marks[i] === m}
                    aria-label={label}
                    onClick={() => onMark(i, marks[i] === m ? "unmarked" : m)}
                    className={cn(
                      "flex size-11 items-center justify-center rounded-xl border-2 transition sm:size-12",
                      marks[i] === m ? `${color} border-transparent text-white` : "border-border text-muted-foreground",
                    )}
                  >
                    <Icon className="size-6" />
                  </button>
                ))}
              </div>
            </li>
          )
        })}
      </ol>
    </div>
  )
}

/** Compact recorder for the letter grid: record -> stop -> "Suggest marks". */
export function LetterRecorder({
  maxSeconds,
  busy,
  status,
  onRecorded,
}: {
  maxSeconds: number
  busy: boolean
  status: "idle" | "suggesting" | "suggested" | "failed"
  onRecorded: (blob: Blob, seconds: number) => void
}) {
  const { t } = useTranslation()
  const support = recorderSupport()
  const recRef = useRef<WavRecorder | null>(null)
  const [active, setActive] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [level, setLevel] = useState(0)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!active) return
    const id = window.setInterval(() => {
      const e = recRef.current?.elapsedSeconds ?? 0
      setElapsed(e)
      if (e >= maxSeconds) void stop()
    }, 200)
    return () => window.clearInterval(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, maxSeconds])
  useEffect(() => () => void recRef.current?.cancel(), [])

  async function start() {
    setError(null)
    const rec = new WavRecorder()
    rec.onLevel = (rms) => setLevel(rms)
    try {
      await rec.start()
      recRef.current = rec
      setElapsed(0)
      setActive(true)
    } catch (err) {
      setError((err as Error).message === "insecure" ? t("assess.needsHttps") : t("assess.micDenied"))
    }
  }
  async function stop() {
    const rec = recRef.current
    if (!rec) return
    recRef.current = null
    setActive(false)
    setLevel(0)
    try {
      const { blob, seconds } = await rec.stop()
      onRecorded(blob, seconds)
    } catch {
      setError(t("errors.generic"))
    }
  }

  const s = Math.floor(elapsed)
  const clock = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`
  return (
    <div className="space-y-2 rounded-2xl border border-dashed bg-muted/40 p-3">
      <p className="text-sm">{t("assess.letterRecordHint")}</p>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant={active ? "destructive" : "outline"}
          disabled={!support.ok || busy}
          onClick={() => (active ? void stop() : void start())}
          className="min-h-11"
        >
          {active ? <SquareIcon className="fill-current" /> : <MicIcon />}
          {active ? `${t("common.stop")} · ${clock}` : t("assess.recordLetters")}
        </Button>
        {active ? <LevelMeter level={level} /> : null}
        {status === "suggesting" ? (
          <span className="inline-flex items-center gap-1 text-sm text-muted-foreground">
            <Loader2Icon className="size-4 animate-spin" /> {t("assess.suggesting")}
          </span>
        ) : status === "suggested" ? (
          <span className="text-sm font-semibold text-mark-read">{t("assess.suggested")}</span>
        ) : status === "failed" ? (
          <span className="text-sm text-destructive">{t("assess.suggestFailed")}</span>
        ) : null}
      </div>
      {error ? <p className="text-sm text-destructive">{error}</p> : null}
    </div>
  )
}
