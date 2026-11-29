import { useTranslation } from "react-i18next"

import type { Bilingual, Lang } from "./types"

/** Pick the string for the current UI language from a {te,en} pair. */
export function pick(b: Bilingual | null | undefined, lang: string): string {
  if (!b) return ""
  return (lang === "te" ? b.te : b.en) || b.en || b.te || ""
}

export function useUiLang(): Lang {
  const { i18n } = useTranslation()
  return i18n.language === "te" ? "te" : "en"
}

export function useBi() {
  const lang = useUiLang()
  return (b: Bilingual | null | undefined) => pick(b, lang)
}

export function formatDate(iso: string | null | undefined, lang: string): string {
  if (!iso) return "—"
  const d = new Date(iso)
  return d.toLocaleDateString(lang === "te" ? "te-IN" : "en-IN", { day: "numeric", month: "short", year: "numeric" })
}

export function pct(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`
}
