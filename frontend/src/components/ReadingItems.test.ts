import "@/i18n"

import { createElement } from "react"
import { renderToStaticMarkup } from "react-dom/server"
import { describe, expect, it } from "vitest"

import { MarkedPassage } from "./MarkedPassage"
import { NumberedItems } from "./ReadingItems"
import { ReadingStep } from "@/features/assess/ReadingStep"
import type { Lang, Level, Mode, Passage, WordResult } from "@/lib/types"

const word = (index: number, expected: string): WordResult => ({
  index,
  expected,
  heard: expected,
  mark: "read",
  start: index * 0.5,
  end: index * 0.5 + 0.4,
  score: 0.99,
  source: "model",
  detail: {},
})

const passageFor = (lang: Lang, level: Level, mode: Mode): Passage => ({
  id: 1,
  slug: `${lang}-${level}`,
  lang,
  level,
  difficulty: "medium",
  mode,
  title: "Test",
  text: lang === "en" ? "I see a cat. The cat is black." : "రాము బడికి వెళ్ళాడు. సీత పాట పాడింది.",
  items: mode === "oral_reading" ? [] : lang === "en" ? ["cat", "dog"] : ["కాకి", "పులి"],
  word_count: 6,
  sentences: [
    [0, 3],
    [4, 7],
  ],
  metrics: {},
  status: "seed",
  source: "test",
  topic: "test",
  grade_hint: 1,
  rules_version: "1",
  created_at: null,
})

describe("numbered list scope", () => {
  it("renders numbered tiles for NumberedItems", () => {
    const html = renderToStaticMarkup(
      createElement(NumberedItems<string>, {
        items: ["cat", "dog"],
        lang: "en",
        render: (x: string) => x,
      }),
    )
    expect(html).toContain("<ol")
    expect(html).toContain(">1<")
    expect(html).toContain(">2<")
  })

  it.each<[Lang, Mode]>([
    ["en", "word_list"],
    ["te", "word_list"],
    ["en", "item_check"],
    ["te", "item_check"],
  ])("MarkedPassage renders a numbered list for %s %s", (lang, mode) => {
    const words = [word(0, lang === "en" ? "cat" : "కాకి"), word(1, lang === "en" ? "dog" : "పులి")]
    const html = renderToStaticMarkup(createElement(MarkedPassage, { words, lang, mode }))
    expect(html).toContain("<ol")
    expect(html).toContain(">1<")
    expect(html).toContain(">2<")
  })

  it.each<Lang>(["en", "te"])("MarkedPassage does not render a numbered list for %s oral_reading", (lang) => {
    const words = [word(0, lang === "en" ? "I" : "రాము"), word(1, lang === "en" ? "see" : "బడికి")]
    const html = renderToStaticMarkup(createElement(MarkedPassage, { words, lang, mode: "oral_reading" }))
    expect(html).not.toContain("<ol")
    expect(html).not.toContain("<li")
  })

  it.each<Lang>(["en", "te"])("ReadingStep renders a numbered list for %s word_list", (lang) => {
    const html = renderToStaticMarkup(
      createElement(ReadingStep, {
        passage: passageFor(lang, "word", "word_list"),
        lang,
        maxSeconds: 60,
        recording: null,
        onRecording: () => {},
        submit: { pending: false, label: "Score", onClick: () => {} },
      }),
    )
    expect(html).toContain("<ol")
    expect(html).toContain(">1<")
    expect(html).toContain(">2<")
  })

  it.each<[Lang, Level]>([
    ["en", "sentence"],
    ["te", "sentence"],
    ["en", "paragraph"],
    ["te", "paragraph"],
    ["en", "story"],
    ["te", "story"],
  ])("ReadingStep does not render a numbered list for %s %s (oral_reading)", (lang, level) => {
    const p = passageFor(lang, level, "oral_reading")
    const html = renderToStaticMarkup(
      createElement(ReadingStep, {
        passage: p,
        lang,
        maxSeconds: 60,
        recording: null,
        onRecording: () => {},
        submit: { pending: false, label: "Score", onClick: () => {} },
      }),
    )
    expect(html).not.toContain("<ol")
    expect(html).not.toContain("<li")
    expect(html).toContain(p.text)
  })
})
