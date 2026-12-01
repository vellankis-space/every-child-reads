import { motion, useReducedMotion } from "motion/react"

import { NumberedItems, OrderBadge } from "@/components/ReadingItems"
import type { Lang, Mode, WordResult } from "@/lib/types"
import { cn } from "@/lib/utils"

export function MarkedPassage({
  words,
  lang,
  selected,
  onSelect,
  animate = true,
  className,
  mode,
  sentences,
}: {
  words: WordResult[]
  lang: Lang
  selected?: number | null
  onSelect?: (w: WordResult) => void
  animate?: boolean
  className?: string
  /** List modes render numbered tiles; passages render one numbered sentence per line. */
  mode?: Mode
  /** Inclusive [start, end] token ranges per sentence (``passage.sentences``). */
  sentences?: number[][]
}) {
  const reduce = useReducedMotion()
  const stagger = animate && !reduce ? 0.035 : 0

  const word = (w: WordResult, i: number, extra?: string) => {
    const interactive = !!onSelect && w.mark !== "not_reached"
    const Comp = interactive ? motion.button : motion.span
    return (
      <Comp
        key={w.index}
        type={interactive ? "button" : undefined}
        initial={stagger ? { opacity: 0.15 } : false}
        animate={{ opacity: 1 }}
        transition={{ delay: i * stagger, duration: 0.25 }}
        onClick={interactive ? () => onSelect?.(w) : undefined}
        className={cn(
          "mark-word inline-block max-w-full break-words font-telugu",
          `mark-${w.mark}`,
          interactive && "cursor-pointer hover:bg-black/5 focus-visible:ring-2 focus-visible:ring-ring",
          selected === w.index && "bg-black/10 ring-2 ring-ring",
          extra,
        )}
        data-mark={w.mark}
        aria-label={`${w.index + 1}. ${w.expected}: ${w.mark}${w.heard ? `, heard ${w.heard}` : ""}`}
      >
        {w.expected}
        {Array.isArray(w.detail?.events) && (w.detail.events as unknown[]).length ? (
          <sup aria-hidden className="ml-0.5 font-sans text-[0.55em] text-muted-foreground">
            •
          </sup>
        ) : null}
      </Comp>
    )
  }

  if (mode === "word_list" || mode === "item_check") {
    return (
      <div lang={lang} className={cn("reading-surface text-[1.35rem] leading-snug md:text-[1.6rem]", className)} aria-label="word by word result">
        <NumberedItems items={words} lang={lang} render={(w, i) => word(w, i)} />
      </div>
    )
  }

  const groups = sentenceGroups(words, sentences)
  return (
    <ol lang={lang} className={cn("reading-surface space-y-1 text-[1.35rem] leading-[2.1] md:text-[1.6rem]", className)} aria-label="word by word result">
      {groups.map((g, gi) => (
        <li key={gi} className="flex items-start gap-2">
          {groups.length > 1 ? <OrderBadge n={gi + 1} className="mt-[0.6em]" /> : null}
          <span className="min-w-0 flex-1">{g.map(({ w, i }) => word(w, i, "mr-[0.35em]"))}</span>
        </li>
      ))}
    </ol>
  )
}

function sentenceGroups(words: WordResult[], sentences?: number[][]): { w: WordResult; i: number }[][] {
  const indexed = words.map((w, i) => ({ w, i }))
  if (!sentences?.length) return [indexed]
  const groups: { w: WordResult; i: number }[][] = sentences.map(() => [])
  const rest: { w: WordResult; i: number }[] = []
  for (const it of indexed) {
    const g = sentences.findIndex(([s, e]) => it.w.index >= s && it.w.index <= e)
    if (g >= 0) groups[g].push(it)
    else rest.push(it)
  }
  if (rest.length) groups.push(rest)
  return groups.filter((g) => g.length)
}

const LEGEND: WordResult["mark"][] = ["read", "substituted", "mispronounced", "skipped", "not_reached", "uncertain"]

export function MarkLegend({ t }: { t: (k: string) => string }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {LEGEND.map((m) => (
        <li key={m} className="flex items-center gap-1.5">
          <span className={cn("mark-word font-telugu text-sm font-bold", `mark-${m}`)}>అ</span>
          {t(`results.legend.${m}`)}
        </li>
      ))}
    </ul>
  )
}
