import { useState } from "react"
import { useTranslation } from "react-i18next"
import { useNavigate } from "react-router"

import { useEnterPin } from "@/api/hooks"
import { ChunkyButton } from "@/components/ChunkyButton"
import { LangToggle } from "@/components/LangToggle"
import { Input } from "@/components/ui/input"

export function PinPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [pin, setPin] = useState("")
  const enter = useEnterPin()

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    enter.mutate(pin, { onSuccess: () => navigate("/login", { replace: true }) })
  }

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center bg-cream px-6">
      <div className="absolute top-4 right-4">
        <LangToggle />
      </div>
      <div className="w-full max-w-sm space-y-6 text-center">
        <div>
          <div className="mx-auto mb-4 flex size-20 items-center justify-center rounded-3xl bg-saffron text-4xl text-white shadow-lg">
            <span aria-hidden>అ</span>
          </div>
          <h1 className="font-heading text-3xl font-extrabold text-saffron">{t("pin.title")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">{t("pin.subtitle")}</p>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <Input
            inputMode="numeric"
            autoFocus
            aria-label={t("pin.placeholder")}
            placeholder={t("pin.placeholder")}
            value={pin}
            onChange={(e) => setPin(e.target.value)}
            className="h-14 text-center font-heading text-2xl tracking-[0.5em]"
          />
          {enter.isError ? (
            <p className="text-sm font-semibold text-destructive" role="alert">
              {t("pin.wrong")}
            </p>
          ) : null}
          <ChunkyButton type="submit" disabled={!pin || enter.isPending}>
            {t("pin.button")}
          </ChunkyButton>
        </form>
        <p className="text-xs text-muted-foreground">{t("common.onDevice")}</p>
      </div>
    </div>
  )
}
