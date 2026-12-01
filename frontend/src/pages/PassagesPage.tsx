import { ArchiveIcon, CheckCircle2Icon, PencilIcon, PlusIcon, XCircleIcon } from "lucide-react"
import { useEffect, useState } from "react"
import { useTranslation } from "react-i18next"
import { useOutletContext } from "react-router"
import { toast } from "sonner"

import { useArchivePassage, useMeta, usePassages, useSavePassage } from "@/api/hooks"
import { DifficultyBadge, useDifficultyLabel } from "@/components/DifficultyBadge"
import { LevelBadge } from "@/components/LevelBadge"
import { DemoBanner, EmptyState, ErrorState, Loading } from "@/components/States"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { api, ApiError } from "@/lib/api"
import { DIFFICULTIES, type ContentMeta, type Difficulty, type Lang, type Level, type Passage, type Persona } from "@/lib/types"
import { cn } from "@/lib/utils"

export function PassagesPage() {
  const { t } = useTranslation()
  const { user } = useOutletContext<{ user: Persona }>()
  const canArchive = user.role === "admin"
  const meta = useMeta()
  const [lang, setLang] = useState<Lang>("te")
  const [level, setLevel] = useState<Level | "all">("all")
  const list = usePassages({ lang, level: level === "all" ? undefined : level })
  const archive = useArchivePassage()
  const [editing, setEditing] = useState<Passage | null | "new">(null)

  if (meta.isLoading) return <Loading />
  if (meta.error) return <ErrorState error={meta.error} onRetry={() => void meta.refetch()} />
  if (!meta.data) return null
  const levels = meta.data.ladder.filter((l) => l !== "beginner")

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-2xl font-extrabold">{t("passages.title")}</h1>
        <Button onClick={() => setEditing("new")} className="h-10 rounded-xl">
          <PlusIcon /> {t("passages.add")}
        </Button>
      </div>
      <DemoBanner />
      <div className="flex flex-wrap gap-2">
        <div className="inline-flex rounded-full border bg-card p-0.5 text-sm font-semibold">
          {(["te", "en"] as Lang[]).map((l) => (
            <button key={l} type="button" onClick={() => setLang(l)} aria-pressed={lang === l} className={cn("rounded-full px-3 py-1.5 max-md:min-h-11", lang === l ? "bg-saffron text-white" : "text-muted-foreground")}>
              {l === "te" ? t("common.telugu") : t("common.english")}
            </button>
          ))}
        </div>
        <button type="button" onClick={() => setLevel("all")} className={cn("inline-flex items-center rounded-full border-2 px-3 text-sm font-semibold max-md:min-h-11", level === "all" ? "border-foreground" : "border-transparent text-muted-foreground")}>
          {t("common.all")}
        </button>
        {levels.map((l) => (
          <button key={l} type="button" onClick={() => setLevel(l)} className={cn("inline-flex items-center rounded-full border-2 p-0.5 max-md:min-h-11", level === l ? "border-foreground" : "border-transparent opacity-70")} aria-pressed={level === l}>
            <LevelBadge level={l} size="sm" showEnglishLadder={lang === "en"} />
          </button>
        ))}
      </div>

      {list.isLoading ? <Loading /> : null}
      {list.data?.length === 0 ? <EmptyState title={t("passages.title")} /> : null}
      <ul className="grid gap-3 md:grid-cols-2">
        {list.data?.map((p) => (
          <li key={p.id} className="flex flex-col rounded-2xl border bg-card p-4">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="font-heading text-lg leading-snug font-bold break-words" lang={p.lang}>
                  {p.title}
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                  <LevelBadge level={p.level} size="sm" showEnglishLadder={p.lang === "en"} />
                  <DifficultyBadge difficulty={p.difficulty} />
                  <span>{t("passages.wordCount", { count: p.word_count })}</span>
                  <span className="rounded-full bg-muted px-2 py-0.5">{t(`passages.status.${p.status}`)}</span>
                  {p.metrics?.validation_ok === false ? (
                    <span className="inline-flex items-center gap-1 text-destructive">
                      <XCircleIcon className="size-3.5" /> {t("passages.violations")}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-mark-read">
                      <CheckCircle2Icon className="size-3.5" /> {t("passages.ok")}
                    </span>
                  )}
                </div>
              </div>
              <div className="flex shrink-0 gap-1">
                <Button variant="ghost" size="icon" aria-label={t("common.edit")} onClick={() => setEditing(p)}>
                  <PencilIcon />
                </Button>
                {canArchive ? (
                  <Button
                    variant="ghost"
                    size="icon"
                    aria-label={t("passages.archive")}
                    disabled={archive.isPending}
                    onClick={() => {
                      if (!window.confirm(t("passages.archiveConfirm", { title: p.title }))) return
                      archive.mutate(p.id, { onSuccess: () => toast.success(t("passages.archived")) })
                    }}
                  >
                    <ArchiveIcon />
                  </Button>
                ) : null}
              </div>
            </div>
            <p className="mt-2 line-clamp-3 font-telugu text-sm break-words" lang={p.lang}>
              {p.mode === "oral_reading" ? p.text : p.items.join(" · ")}
            </p>
            <p className="mt-2 text-[11px] text-muted-foreground">{p.source}</p>
          </li>
        ))}
      </ul>

      {editing ? <PassageDialog meta={meta.data} passage={editing === "new" ? null : editing} defaultLang={lang} onClose={() => setEditing(null)} /> : null}
    </div>
  )
}

function PassageDialog({ meta, passage, defaultLang, onClose }: { meta: ContentMeta; passage: Passage | null; defaultLang: Lang; onClose: () => void }) {
  const { t } = useTranslation()
  const difficultyLabel = useDifficultyLabel()
  const save = useSavePassage()
  const [lang, setLang] = useState<Lang>(passage?.lang ?? defaultLang)
  const [level, setLevel] = useState<Level>(passage?.level ?? "paragraph")
  const [difficulty, setDifficulty] = useState<Difficulty>(passage?.difficulty ?? "medium")
  const [title, setTitle] = useState(passage?.title ?? "")
  const [text, setText] = useState(passage?.text ?? "")
  const [items, setItems] = useState((passage?.items ?? []).join("\n"))
  const [topic, setTopic] = useState(passage?.topic ?? "")
  const [grade, setGrade] = useState(passage?.grade_hint ? String(passage.grade_hint) : "")
  const [check, setCheck] = useState<{ ok: boolean; violations: string[]; metrics: Record<string, unknown> } | null>(null)
  const [force, setForce] = useState(false)
  const mode = meta.levels[level]?.mode ?? "oral_reading"
  const isText = mode === "oral_reading"

  useEffect(() => setCheck(null), [lang, level, text, items])

  const body = () => ({
    lang,
    level,
    difficulty,
    mode,
    title,
    text: isText ? text : "",
    items: isText ? [] : items.split("\n").map((s) => s.trim()).filter(Boolean),
    topic,
    grade_hint: grade ? Number(grade) : null,
    status: passage?.status ?? "custom",
    force,
  })

  async function validate() {
    try {
      const r = await api.post<{ ok: boolean; violations: string[]; metrics: Record<string, unknown> }>("/api/passages/validate", body())
      setCheck(r)
    } catch (err) {
      toast.error(err instanceof ApiError ? String(err.detail) : t("errors.generic"))
    }
  }

  function submit() {
    save.mutate(
      { id: passage?.id, body: body() },
      {
        onSuccess: () => {
          toast.success(t("common.save"))
          onClose()
        },
        onError: (err) => {
          if (err instanceof ApiError && typeof err.detail === "object" && err.detail && "reason" in err.detail && err.detail.reason === "passage_in_use") {
            toast.error(t("passages.inUse"))
          } else if (err instanceof ApiError && typeof err.detail === "object" && err.detail && "violations" in err.detail) {
            const d = err.detail as { violations: string[]; metrics: Record<string, unknown> }
            setCheck({ ok: false, violations: d.violations, metrics: d.metrics })
          } else toast.error(err instanceof ApiError ? String(err.detail) : t("errors.generic"))
        },
      },
    )
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[92dvh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{passage ? t("passages.edit") : t("passages.add")}</DialogTitle>
          <DialogDescription>{t("passages.reviewNote")}</DialogDescription>
        </DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1">
            <Label>{t("common.language")}</Label>
            <Select value={lang} onValueChange={(v) => setLang(v as Lang)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="te">{t("common.telugu")}</SelectItem>
                <SelectItem value="en">{t("common.english")}</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>{t("passages.level")}</Label>
            <Select value={level} onValueChange={(v) => setLevel(v as Level)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {meta.ladder
                  .filter((l) => l !== "beginner")
                  .map((l) => (
                    <SelectItem key={l} value={l}>
                      {lang === "en" ? meta.levels[l].label_en_ladder : meta.levels[l].label.te} · {meta.levels[l].mode}
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label>{t("passages.difficulty")}</Label>
            <Select value={difficulty} onValueChange={(v) => setDifficulty(v as Difficulty)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {DIFFICULTIES.map((d) => (
                  <SelectItem key={d} value={d}>
                    {difficultyLabel(d)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="p-grade">{t("passages.gradeHint")}</Label>
            <Input id="p-grade" inputMode="numeric" value={grade} onChange={(e) => setGrade(e.target.value)} />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="p-title">{t("passages.titleField")}</Label>
            <Input id="p-title" value={title} onChange={(e) => setTitle(e.target.value)} lang={lang} />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="p-body">{isText ? t("passages.text") : t("passages.items")}</Label>
            <Textarea id="p-body" rows={isText ? 7 : 8} lang={lang} className="font-telugu text-base" value={isText ? text : items} onChange={(e) => (isText ? setText(e.target.value) : setItems(e.target.value))} />
          </div>
          <div className="space-y-1 sm:col-span-2">
            <Label htmlFor="p-topic">{t("passages.topic")}</Label>
            <Input id="p-topic" value={topic} onChange={(e) => setTopic(e.target.value)} />
          </div>
        </div>
        {check ? (
          <div className={cn("rounded-xl border p-3 text-sm", check.ok ? "border-mark-read/30 bg-mark-read/5" : "border-destructive/30 bg-destructive/5")}>
            <div className="font-semibold">{check.ok ? t("passages.ok") : t("passages.violations")}</div>
            {check.violations.length ? (
              <ul className="mt-1 list-disc pl-5 text-xs">
                {check.violations.map((v) => (
                  <li key={v}>{v}</li>
                ))}
              </ul>
            ) : null}
            <p className="mt-1 text-[11px] text-muted-foreground">
              {Object.entries(check.metrics)
                .filter(([, v]) => typeof v === "number")
                .map(([k, v]) => `${k}=${v}`)
                .join(" · ")}
            </p>
            {!check.ok ? (
              <label className="mt-2 flex items-center gap-2 text-xs">
                <input type="checkbox" checked={force} onChange={(e) => setForce(e.target.checked)} /> {t("passages.force")}
              </label>
            ) : null}
          </div>
        ) : null}
        <DialogFooter>
          <Button variant="outline" onClick={() => void validate()}>
            {t("passages.validate")}
          </Button>
          <Button disabled={!title || save.isPending || (!isText ? !items.trim() : !text.trim())} onClick={submit}>
            {t("common.save")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
