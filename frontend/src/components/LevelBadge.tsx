import { useMeta } from "@/api/hooks"
import { useBi } from "@/lib/i18n-helpers"
import type { Level } from "@/lib/types"
import { cn } from "@/lib/utils"

const FALLBACK: Record<string, string> = {
  beginner: "#94a3b8",
  letter: "#f87171",
  word: "#f59e0b",
  sentence: "#84cc16",
  paragraph: "#14b8a6",
  story: "#22c55e",
}

export function levelColor(level: string | null | undefined, colors?: Record<string, string>): string {
  if (!level) return "#cbd5e1"
  return colors?.[level] ?? FALLBACK[level] ?? "#cbd5e1"
}

export function LevelBadge({
  level,
  size = "md",
  className,
  showEnglishLadder = false,
}: {
  level: Level | string | null | undefined
  size?: "sm" | "md" | "lg" | "xl"
  className?: string
  showEnglishLadder?: boolean
}) {
  const { data: meta } = useMeta()
  const bi = useBi()
  const def = level ? meta?.levels[level as Level] : undefined
  const label = def ? (showEnglishLadder ? def.label_en_ladder : bi(def.label)) : (level ?? "—")
  const color = levelColor(level, meta ? Object.fromEntries(Object.entries(meta.levels).map(([k, v]) => [k, v.color])) : undefined)
  const sizes = {
    sm: "h-6 px-2 text-xs",
    md: "h-8 px-3 text-sm",
    lg: "h-10 px-4 text-base",
    xl: "h-14 px-6 text-2xl",
  }[size]
  return (
    <span
      data-level={level}
      className={cn("inline-flex items-center gap-1.5 rounded-full font-heading leading-none font-bold whitespace-nowrap text-white", sizes, className)}
      style={{ backgroundColor: color }}
    >
      {/* Baloo reserves tall ascent (Telugu vowel signs), so a centred line box reads high: nudge the ink down. */}
      <span className="translate-y-[0.1em]">{label}</span>
    </span>
  )
}

export function LevelDot({ level, className }: { level: string | null | undefined; className?: string }) {
  const { data: meta } = useMeta()
  const color = levelColor(level, meta ? Object.fromEntries(Object.entries(meta.levels).map(([k, v]) => [k, v.color])) : undefined)
  return <span className={cn("inline-block size-3 rounded-full", className)} style={{ backgroundColor: color }} />
}
