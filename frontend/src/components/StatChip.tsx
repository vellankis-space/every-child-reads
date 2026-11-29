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
        "flex min-w-0 flex-1 flex-col items-center rounded-2xl border bg-card px-3 py-3 text-center",
        tone === "good" && "border-mark-read/30 bg-mark-read/5",
        tone === "warn" && "border-mark-substituted/30 bg-mark-substituted/5",
        className,
      )}
    >
      <div className="font-heading text-2xl font-extrabold leading-none tabular-nums">{value}</div>
      <div className="mt-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{label}</div>
      {sub ? <div className="text-[11px] text-muted-foreground">{sub}</div> : null}
    </div>
  )
}
