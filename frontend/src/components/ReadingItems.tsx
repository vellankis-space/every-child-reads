import type { ReactNode } from "react"

import { cn } from "@/lib/utils"

/** Mirrors backend `text/normalize.py SENTENCE_END`: ., !, ?, danda/double danda, then closing quotes. */
const SENTENCE_END = /[.!?।॥]+["'”’)\]]*$/u

/** Split passage text into sentences the same way the backend tokeniser counts them. */
export function splitSentences(text: string): string[] {
  const words = text.normalize("NFC").replace(/\s+/g, " ").trim().split(" ").filter(Boolean)
  const out: string[] = []
  let cur: string[] = []
  for (const w of words) {
    cur.push(w)
    if (SENTENCE_END.test(w)) {
      out.push(cur.join(" "))
      cur = []
    }
  }
  if (cur.length) out.push(cur.join(" "))
  return out
}

/** Small circled number shown before each item / sentence so the reading order is unambiguous. */
export function OrderBadge({ n, active, className }: { n: number; active?: boolean; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-flex size-6 shrink-0 items-center justify-center rounded-full font-sans text-xs font-bold tabular-nums",
        active ? "bg-saffron text-white" : "bg-foreground/10 text-muted-foreground",
        className,
      )}
    >
      {n}
    </span>
  )
}

/**
 * Word / letter list in reading order: numbered tiles that fill row by row, so "1 → 2 → 3…" is
 * visible on any width. One column on very narrow phones.
 */
export function NumberedItems<T>({
  items,
  lang,
  render,
  className,
  itemClassName,
  active,
  onSelect,
}: {
  items: T[]
  lang: string
  render: (item: T, i: number) => ReactNode
  className?: string
  itemClassName?: (item: T, i: number) => string | undefined
  active?: number | null
  onSelect?: (i: number) => void
}) {
  return (
    <ol lang={lang} className={cn("grid grid-cols-1 gap-2 min-[360px]:grid-cols-2 sm:grid-cols-3", className)}>
      {items.map((item, i) => {
        const Comp = onSelect ? "button" : "div"
        return (
          <li key={i} className="min-w-0">
            <Comp
              type={onSelect ? "button" : undefined}
              onClick={onSelect ? () => onSelect(i) : undefined}
              aria-current={active === i ? "step" : undefined}
              className={cn(
                "flex w-full min-w-0 items-center gap-2 rounded-2xl border border-foreground/10 bg-white/60 px-2 py-1.5 text-left",
                active === i && "border-saffron ring-2 ring-saffron/40",
                itemClassName?.(item, i),
              )}
            >
              <OrderBadge n={i + 1} active={active === i} />
              <span className="min-w-0 flex-1 py-0.5 leading-snug break-words">{render(item, i)}</span>
            </Comp>
          </li>
        )
      })}
    </ol>
  )
}

/**
 * Passage laid out one numbered sentence per line. Tapping a sentence moves the highlight
 * ("finger pointer") so the teacher can show the child where to continue.
 */
export function GuidedPassage({
  text,
  lang,
  active,
  onActive,
}: {
  text: string
  lang: string
  active: number | null
  onActive: (i: number | null) => void
}) {
  const sentences = splitSentences(text)
  return (
    <ol lang={lang} className="space-y-1">
      {sentences.map((s, i) => (
        <li key={i}>
          <button
            type="button"
            onClick={() => onActive(active === i ? null : i)}
            aria-current={active === i ? "step" : undefined}
            className={cn(
              "flex w-full items-start gap-2 rounded-xl px-1 text-left transition-colors",
              active === i ? "bg-saffron/15 ring-2 ring-saffron/50" : active !== null && i < active ? "opacity-60" : "",
            )}
          >
            <OrderBadge n={i + 1} active={active === i} className="mt-[0.55em]" />
            <span className="min-w-0 flex-1 break-words">{s}</span>
          </button>
        </li>
      ))}
    </ol>
  )
}
