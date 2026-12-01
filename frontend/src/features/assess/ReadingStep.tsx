import { MicIcon, RotateCcwIcon, SquareIcon, UploadIcon } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { useTranslation } from "react-i18next"

import { recorderSupport, WavRecorder } from "@/audio/recorder"
import { ChunkyButton } from "@/components/ChunkyButton"
import { GuidedPassage, NumberedItems } from "@/components/ReadingItems"
import { LevelMeter } from "@/components/RecordRing"
import { Button } from "@/components/ui/button"
import type { Lang, Passage } from "@/lib/types"
import { cn } from "@/lib/utils"

export interface Recording {
  blob: Blob
  seconds: number
  source: "mic" | "upload"
  name?: string
}

export function ReadingStep({
  passage,
  lang,
  maxSeconds,
  recording,
  onRecording,
  submit,
}: {
  passage: Passage
  lang: Lang
  maxSeconds: number
  recording: Recording | null
  onRecording: (r: Recording | null) => void
  /** The bottom bar records first, then turns into the submit button once there is audio. */
  submit: { pending: boolean; label: string; onClick: () => void }
}) {
  const { t } = useTranslation()
  const support = recorderSupport()
  const recRef = useRef<WavRecorder | null>(null)
  const [active, setActive] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [level, setLevel] = useState(0)
  const [micError, setMicError] = useState<string | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)
  /** Teacher's "finger pointer": the sentence / item currently being read (UI only). */
  const [pointer, setPointer] = useState<number | null>(null)

  useEffect(() => {
    if (!recording) {
      setPreviewUrl(null)
      return
    }
    const url = URL.createObjectURL(recording.blob)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [recording])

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
    setMicError(null)
    onRecording(null)
    const rec = new WavRecorder()
    rec.onLevel = (rms) => setLevel(rms)
    try {
      await rec.start()
      recRef.current = rec
      setElapsed(0)
      setActive(true)
    } catch (err) {
      const reason = (err as Error).message
      setMicError(reason === "insecure" ? t("assess.needsHttps") : t("assess.micDenied"))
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
      onRecording({ blob, seconds, source: "mic" })
    } catch {
      setMicError(t("errors.generic"))
    }
  }

  function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (!f) return
    onRecording({ blob: f, seconds: 0, source: "upload", name: f.name })
    e.target.value = ""
  }

  const isList = passage.mode === "word_list"

  return (
    <div className="space-y-5 short:space-y-2">
      <p className="text-center text-xs text-muted-foreground short:hidden">{t(isList ? "assess.orderHintList" : "assess.orderHintPassage")}</p>
      <div className="reading-surface" lang={lang} aria-live="off">
        {isList ? (
          <NumberedItems
            items={passage.items}
            lang={lang}
            active={pointer}
            onSelect={(i) => setPointer(pointer === i ? null : i)}
            className="text-[clamp(1.25rem,5vw,2rem)]"
            render={(it) => <span className="font-bold">{it}</span>}
          />
        ) : (
          <GuidedPassage text={passage.text} lang={lang} active={pointer} onActive={setPointer} />
        )}
      </div>

      <div className="flex flex-col items-center gap-3">
        <p className={cn("text-center text-sm", active ? "font-semibold text-saffron" : "text-muted-foreground")} aria-live="polite">
          {active ? t("assess.listening") : recording ? (recording.source === "mic" ? `${Math.round(recording.seconds)} s` : recording.name) : t("assess.tapStart")}
        </p>
        {!support.ok ? <p className="text-center text-sm text-destructive">{support.reason === "insecure" ? t("assess.needsHttps") : t("assess.micDenied")}</p> : null}
        {micError ? (
          <p className="text-center text-sm text-destructive" role="alert">
            {micError}
          </p>
        ) : null}
        {previewUrl && !active ? (
          <div className="flex w-full min-w-0 items-center gap-2">
            <audio controls src={previewUrl} className="h-10 min-w-0 flex-1" />
            <Button variant="outline" size="icon-lg" className="shrink-0" aria-label={t("progress.rerecord")} onClick={() => onRecording(null)}>
              <RotateCcwIcon />
            </Button>
          </div>
        ) : null}
        <div className="w-full">
          <input ref={fileRef} type="file" accept="audio/wav,audio/x-wav,audio/flac,.wav,.flac" className="hidden" onChange={onFile} />
          <Button type="button" variant="ghost" className="w-full text-muted-foreground" onClick={() => fileRef.current?.click()} disabled={active}>
            <UploadIcon /> {t("assess.upload")}
          </Button>
          <p className="text-center text-[11px] text-muted-foreground">{t("assess.uploadHint", { seconds: maxSeconds + 15 })}</p>
        </div>
      </div>

      <div className="sticky bottom-0 -mx-4 space-y-2 border-t bg-background/95 px-4 pt-3 pb-[calc(env(safe-area-inset-bottom)+12px)] backdrop-blur short:space-y-1 short:pt-1.5 short:pb-[calc(env(safe-area-inset-bottom)+6px)]">
        {active ? <LevelMeter level={level} className="mx-auto" /> : null}
        {recording && !active ? (
          <ChunkyButton disabled={submit.pending} onClick={submit.onClick}>
            {submit.label}
          </ChunkyButton>
        ) : (
          <ChunkyButton
            className={cn(active && "bg-destructive")}
            disabled={!support.ok}
            onClick={() => (active ? void stop() : void start())}
            aria-label={active ? t("common.stop") : t("common.start")}
          >
            {active ? <SquareIcon className="mr-2 inline size-5 fill-current" /> : <MicIcon className="mr-2 inline size-5" />}
            {active ? `${t("common.stop")} · ${fmt(elapsed)} / ${fmt(maxSeconds)}` : t("common.start")}
          </ChunkyButton>
        )}
      </div>
    </div>
  )
}

function fmt(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`
}

export function SubmitBar({ disabled, pending, label, onClick }: { disabled: boolean; pending: boolean; label: string; onClick: () => void }) {
  return (
    <div className="sticky bottom-0 -mx-4 border-t bg-background/95 px-4 pt-3 pb-[calc(env(safe-area-inset-bottom)+12px)] backdrop-blur">
      <ChunkyButton disabled={disabled || pending} onClick={onClick}>
        {label}
      </ChunkyButton>
    </div>
  )
}
