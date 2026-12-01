import { describe, expect, it } from "vitest"

import { splitSentences } from "./ReadingItems"

describe("splitSentences", () => {
  it("splits on sentence-ending punctuation and keeps closing quotes", () => {
    expect(splitSentences('The cat sat. "Run!" said Ann.  Ok')).toEqual(["The cat sat.", '"Run!"', "said Ann.", "Ok"])
  })
  it("handles Telugu text and the danda", () => {
    expect(splitSentences("ఒక కాకి ఉంది. అది ఎగిరింది।")).toEqual(["ఒక కాకి ఉంది.", "అది ఎగిరింది।"])
  })
  it("returns nothing for blank text", () => {
    expect(splitSentences("   ")).toEqual([])
  })
})
