import { cn } from "@/lib/utils"

export function StatChip({
  label,
  value,
  sub,
  className,
  tone = "default",
}: {
  label: string
  value: string | number
  sub?: string
  className?: string
  tone?: "default" | "good" | "warn"
}) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-1 flex-col items-center rounded-2xl border bg-card px-2 py-2.5 text-center sm:px-3 sm:py-3",
        tone === "good" && "border-mark-read/30 bg-mark-read/5",
        tone === "warn" && "border-mark-substituted/30 bg-mark-substituted/5",
        className,
      )}
    >
      <div className="font-heading text-xl font-extrabold leading-none tabular-nums sm:text-2xl">{value}</div>
      <div className="mt-1 text-[11px] leading-tight font-semibold uppercase tracking-wide text-muted-foreground break-words sm:text-xs">{label}</div>
      {sub ? <div className="text-[11px] text-muted-foreground">{sub}</div> : null}
    </div>
  )
}
