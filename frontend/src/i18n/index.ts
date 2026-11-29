import i18n from "i18next"
import { initReactI18next } from "react-i18next"

import en from "./en.json"
import te from "./te.json"

export const UI_LANG_KEY = "ecr.uiLang"

const saved = typeof localStorage !== "undefined" ? localStorage.getItem(UI_LANG_KEY) : null

void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, te: { translation: te } },
  lng: saved === "en" || saved === "te" ? saved : "te",
  fallbackLng: "en",
  interpolation: { escapeValue: false },
  returnNull: false,
})

i18n.on("languageChanged", (lng) => {
  try {
    localStorage.setItem(UI_LANG_KEY, lng)
  } catch {
    /* private mode */
  }
  if (typeof document !== "undefined") document.documentElement.lang = lng
})

if (typeof document !== "undefined") document.documentElement.lang = i18n.language

export default i18n
