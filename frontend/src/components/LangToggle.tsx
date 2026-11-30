import { useTranslation } from "react-i18next"

import { cn } from "@/lib/utils"

/** UI language switch (te/en). Persisted by i18n/index.ts. */
export function LangToggle({ className }: { className?: string }) {
  const { i18n, t } = useTranslation()
  const current = i18n.language === "te" ? "te" : "en"
  return (
    <div
      role="radiogroup"
      aria-label={t("me.uiLanguage")}
      className={cn("inline-flex rounded-full border bg-card p-0.5 text-sm font-semibold", className)}
    >
      {(["te", "en"] as const).map((l) => (
        <button
          key={l}
          type="button"
          role="radio"
          aria-checked={current === l}
          onClick={() => void i18n.changeLanguage(l)}
          className={cn(
            "min-w-11 rounded-full px-3 py-1.5 transition-colors max-md:min-h-11",
            current === l ? "bg-saffron text-white" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {l === "te" ? "తె" : "En"}
        </button>
      ))}
    </div>
  )
}
