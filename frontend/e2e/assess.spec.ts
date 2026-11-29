import { expect, test } from "@playwright/test"

const PIN = process.env.E2E_PIN ?? "2026"

test.describe("teacher flow", () => {
  test("pin -> persona -> class -> record -> results -> sheet", async ({ page }) => {
    await page.goto("/pin")
    await page.getByPlaceholder("PIN").fill(PIN)
    await page.getByRole("button", { name: /enter|ప్రవేశించు/i }).click()

    await expect(page).toHaveURL(/\/login/)
    await page.getByRole("button", { name: /teacher|లక్ష్మి/i }).first().click()
    await expect(page).toHaveURL(/\/$/)

    // Home shows the class glance and a start CTA
    await page.getByRole("link", { name: /start an assessment|అంచనా ప్రారంభించండి/i }).click()
    await expect(page).toHaveURL(/\/classes\/\d+/)

    // Pick the first student
    await page.getByRole("link", { name: /^(assess|అంచనా) /i }).first().click()
    await expect(page).toHaveURL(/\/assess\/new/)

    // Language -> English (fake mic fixture is English)
    await page.getByRole("button", { name: /english/i }).click()
    await page.getByRole("button", { name: /next|తరువాత/i }).click()

    // Passage: keep suggested level, pick first passage
    await page.getByRole("button", { pressed: false }).filter({ hasText: /words|పదాలు/ }).first().click()
    await page.getByRole("button", { name: /next|తరువాత/i }).click()

    // Consent
    await page.getByRole("checkbox").first().click()
    await page.getByRole("button", { name: /next|తరువాత/i }).click()

    // Record ~4 s from the fake microphone
    const ring = page.getByRole("button", { name: /start|ప్రారంభించు/i })
    await ring.click()
    await page.waitForTimeout(4000)
    await page.getByRole("button", { name: /stop|ఆపు/i }).click()
    await page.getByRole("button", { name: /score this reading|స్కోరు/i }).click()

    await expect(page).toHaveURL(/\/assessments\/\d+$/)
    await expect(page.getByText(/reading level|పఠన స్థాయి/i)).toBeVisible({ timeout: 30_000 })

    // Word-by-word view and practice sheet
    await expect(page.locator("[data-mark]").first()).toBeVisible()
    await page.getByRole("link", { name: /practice sheet|అభ్యాస పత్రం/i }).click()
    await expect(page).toHaveURL(/\/sheet$/)
    const pdf = page.getByRole("link", { name: /download pdf|PDF/i })
    await expect(pdf).toHaveAttribute("href", /sheet\.pdf$/)
  })
})

test.describe("officials", () => {
  test("DEO drills down District -> Mandal -> School -> Class", async ({ page }) => {
    await page.goto("/pin")
    await page.getByPlaceholder("PIN").fill(PIN)
    await page.getByRole("button", { name: /enter|ప్రవేశించు/i }).click()
    await page.getByRole("button", { name: /DEO/i }).click()
    await expect(page).toHaveURL(/\/dashboard/)
    for (let i = 0; i < 3; i++) {
      await page.getByRole("link", { name: /open|తెరువు/i }).first().click()
      await expect(page).toHaveURL(/scope_type=/)
    }
    await expect(page.getByText(/children|పిల్లలు/i).first()).toBeVisible()
  })

  test("teacher cannot open district scope", async ({ page }) => {
    await page.goto("/pin")
    await page.getByPlaceholder("PIN").fill(PIN)
    await page.getByRole("button", { name: /enter|ప్రవేశించు/i }).click()
    await page.getByRole("button", { name: /teacher|లక్ష్మి/i }).first().click()
    await page.goto("/dashboard?scope_type=district&scope_id=1")
    await expect(page.getByRole("alert")).toBeVisible()
  })
})
