import { MicIcon, SquareIcon } from "lucide-react"

import { cn } from "@/lib/utils"

/** Timer ring + live level meter. The whole ring is the Start/Stop control (large tap target). */
export function RecordRing({
  recording,
  elapsed,
  max,
  level,
  onToggle,
  disabled,
  labelStart,
  labelStop,
}: {
  recording: boolean
  elapsed: number
  max: number
  level: number // 0..1
  onToggle: () => void
  disabled?: boolean
  labelStart: string
  labelStop: string
}) {
  const size = 176
  const stroke = 10
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const progress = Math.min(1, elapsed / max)
  const warn = recording && max - elapsed <= 10
  const pulse = 1 + Math.min(0.18, level * 2.5)
  return (
    <button
      type="button"
      onClick={onToggle}
      disabled={disabled}
      aria-pressed={recording}
      aria-label={recording ? labelStop : labelStart}
      className="relative mx-auto flex items-center justify-center rounded-full outline-none focus-visible:ring-4 focus-visible:ring-ring/50 disabled:opacity-50"
      style={{ width: size, height: size }}
    >
      <svg width={size} height={size} className="absolute inset-0 -rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--border)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={warn ? "var(--mark-skipped)" : "var(--saffron)"}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - progress)}
          style={{ transition: "stroke-dashoffset 250ms linear" }}
        />
      </svg>
      <span
        className={cn(
          "flex size-28 items-center justify-center rounded-full text-white shadow-lg transition-transform",
          recording ? "bg-mark-skipped" : "bg-saffron",
        )}
        style={{ transform: recording ? `scale(${pulse})` : undefined }}
      >
        {recording ? <SquareIcon className="size-10" fill="currentColor" /> : <MicIcon className="size-12" />}
      </span>
      <span className="absolute -bottom-7 font-heading text-lg font-bold tabular-nums">
        {Math.floor(elapsed)}
        <span className="text-muted-foreground"> / {max}s</span>
      </span>
    </button>
  )
}

export function LevelMeter({ level, className }: { level: number; className?: string }) {
  const bars = 12
  const active = Math.round(Math.min(1, level * 6) * bars)
  return (
    <div className={cn("flex h-6 items-end justify-center gap-1", className)} aria-hidden>
      {Array.from({ length: bars }).map((_, i) => (
        <span
          key={i}
          className={cn("w-1.5 rounded-sm transition-colors", i < active ? "bg-saffron" : "bg-border")}
          style={{ height: `${30 + (i / bars) * 70}%` }}
        />
      ))}
    </div>
  )
}
