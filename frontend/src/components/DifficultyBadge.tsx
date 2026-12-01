import { useMeta } from "@/api/hooks"
import { useBi } from "@/lib/i18n-helpers"
import { DIFFICULTIES, type Difficulty } from "@/lib/types"
import { cn } from "@/lib/utils"

/** Three rising bars, 1-3 filled: a colour-neutral signal so it never reads as a level colour. */
export function DifficultyBars({ difficulty, className }: { difficulty: Difficulty; className?: string }) {
  const filled = DIFFICULTIES.indexOf(difficulty) + 1
  return (
    <span aria-hidden className={cn("inline-flex items-end gap-0.5", className)}>
      {[0, 1, 2].map((i) => (
        <span key={i} className={cn("w-1 rounded-sm", i < filled ? "bg-saffron" : "bg-border")} style={{ height: `${6 + i * 3}px` }} />
      ))}
    </span>
  )
}

export function useDifficultyLabel() {
  const { data: meta } = useMeta()
  const bi = useBi()
  return (d: Difficulty) => bi(meta?.difficulties?.[d]?.label) || d
}

export function DifficultyBadge({ difficulty, className }: { difficulty: Difficulty | null | undefined; className?: string }) {
  const label = useDifficultyLabel()
  if (!difficulty) return null
  return (
    <span
      data-difficulty={difficulty}
      className={cn("inline-flex h-6 items-center gap-1.5 rounded-full border bg-background px-2 text-xs font-semibold whitespace-nowrap text-muted-foreground", className)}
    >
      <DifficultyBars difficulty={difficulty} />
      {label(difficulty)}
    </span>
  )
}
