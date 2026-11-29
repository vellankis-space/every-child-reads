import { AlertTriangleIcon, InboxIcon, Loader2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { ApiError } from "@/lib/api"
import { cn } from "@/lib/utils"

export function Loading({ className, label }: { className?: string; label?: string }) {
  const { t } = useTranslation()
  return (
    <div className={cn("flex items-center justify-center gap-2 py-12 text-muted-foreground", className)} role="status">
      <Loader2Icon className="size-5 animate-spin" />
      <span>{label ?? t("common.loading")}</span>
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation()
  let msg = t("errors.generic")
  if (error instanceof ApiError) {
    if (error.status === 403) msg = t("errors.forbidden")
    else if (typeof error.detail === "string") msg = error.detail
  } else if (error instanceof TypeError) msg = t("errors.offline")
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl border border-destructive/30 bg-destructive/5 p-6 text-center" role="alert">
      <AlertTriangleIcon className="size-6 text-destructive" />
      <p className="text-sm">{msg}</p>
      {onRetry ? (
        <Button variant="outline" onClick={onRetry}>
          {t("common.retry")}
        </Button>
      ) : null}
    </div>
  )
}

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed p-8 text-center text-muted-foreground">
      <InboxIcon className="size-6" />
      <p className="font-semibold text-foreground">{title}</p>
      {hint ? <p className="text-sm">{hint}</p> : null}
      {action}
    </div>
  )
}

export function DemoBanner() {
  const { t } = useTranslation()
  return (
    <div className="no-print rounded-lg bg-level-word/15 px-3 py-1 text-center text-[11px] font-semibold uppercase tracking-wide text-level-word">
      {t("common.demoData")}
    </div>
  )
}
