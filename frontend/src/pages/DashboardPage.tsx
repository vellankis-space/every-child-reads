import { ChevronRightIcon, DownloadIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Link, useOutletContext, useSearchParams } from "react-router"
import { Bar, BarChart, CartesianGrid, Cell, Tooltip, XAxis, YAxis } from "recharts"

import { useCycles, useDashboard, useMeta } from "@/api/hooks"
import { LevelBadge, levelColor } from "@/components/LevelBadge"
import { DemoBanner, EmptyState, ErrorState, Loading } from "@/components/States"
import { StatChip } from "@/components/StatChip"
import { Button } from "@/components/ui/button"
import { ChartContainer } from "@/components/ui/chart"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { qs } from "@/lib/api"
import { formatDate, pct, useBi, useUiLang } from "@/lib/i18n-helpers"
import type { DashboardSummary, Lang, Persona, UnitSummary } from "@/lib/types"
import { cn } from "@/lib/utils"

export function DashboardPage() {
  const { t } = useTranslation()
  const bi = useBi()
  const uiLang = useUiLang()
  useOutletContext<{ user: Persona }>()
  const [params, setParams] = useSearchParams()
  const scopeType = params.get("scope_type") ?? undefined
  const scopeId = params.get("scope_id") ? Number(params.get("scope_id")) : undefined
  const cycleId = params.get("cycle") ? Number(params.get("cycle")) : undefined
  const lang = (params.get("lang") as Lang) || "te"
  const q = useDashboard({ scope_type: scopeType, scope_id: scopeId, cycle_id: cycleId, lang })
  const cycles = useCycles()

  const setParam = (k: string, v: string | undefined) => {
    const next = new URLSearchParams(params)
    if (v === undefined || v === "") next.delete(k)
    else next.set(k, v)
    setParams(next, { replace: true })
  }

  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data) return null
  const d = q.data
  const k = d.kpis
  const exportHref = `/api/dashboard/export.csv${qs({ scope_type: d.scope.type, scope_id: d.scope.id, cycle_id: d.cycle?.id, lang })}`
  const unitLink = (u: UnitSummary) => `/dashboard${qs({ scope_type: u.type, scope_id: u.id, cycle: cycleId, lang })}`

  return (
    <div className="min-w-0 space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-extrabold">{t("dashboard.title")}</h1>
          <nav className="mt-1 flex flex-wrap items-center gap-x-1 gap-y-0.5 text-sm leading-snug text-muted-foreground" aria-label="breadcrumb">
            {d.breadcrumb.map((b, i) => (
              <span key={`${b.type}-${b.id}`} className="flex min-w-0 items-center gap-1 break-words">
                {i > 0 ? <ChevronRightIcon className="size-3.5 shrink-0" /> : null}
                {i < d.breadcrumb.length - 1 && b.in_scope !== false ? (
                  <Link className="inline-flex items-center py-1 hover:underline" to={`/dashboard${qs({ scope_type: b.type === "all" ? undefined : b.type, scope_id: b.id ?? undefined, cycle: cycleId, lang })}`}>
                    {bi(b.name)}
                  </Link>
                ) : (
                  <span className={cn("py-1", i === d.breadcrumb.length - 1 && "font-semibold text-foreground")}>{bi(b.name)}</span>
                )}
              </span>
            ))}
          </nav>
        </div>
        {/* Language takes only what it needs so the cycle name ("Cycle 2 · Midline") isn't clipped; stacked below 360 px. */}
        <div className="grid w-full grid-cols-1 gap-2 min-[360px]:grid-cols-[auto_1fr] md:flex md:w-auto md:flex-wrap md:items-center">
          <Select value={lang} onValueChange={(v) => setParam("lang", v)}>
            <SelectTrigger className="h-9 w-full max-md:min-h-11 md:w-32" aria-label={t("common.language")}>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="te">{t("common.telugu")}</SelectItem>
              <SelectItem value="en">{t("common.english")}</SelectItem>
            </SelectContent>
          </Select>
          <Select value={String(d.cycle?.id ?? "")} onValueChange={(v) => setParam("cycle", v)}>
            <SelectTrigger className="h-9 w-full max-md:min-h-11 md:w-44" aria-label={t("dashboard.cycle")}>
              <SelectValue placeholder={t("dashboard.cycle")} />
            </SelectTrigger>
            <SelectContent>
              {cycles.data?.map((c) => (
                <SelectItem key={c.id} value={String(c.id)}>
                  {c.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button asChild variant="outline" size="sm" className="col-span-full max-md:min-h-11">
            <a href={exportHref} download>
              <DownloadIcon /> {t("dashboard.exportCsv")}
            </a>
          </Button>
        </div>
      </div>
      {d.demo_data ? <DemoBanner /> : null}

      <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
        <StatChip label={t("dashboard.students")} value={k.students_total} />
        <StatChip label={t("dashboard.assessed")} value={k.pct_assessed === null ? "—" : `${k.pct_assessed}%`} sub={`${k.assessed}/${k.students_total}`} />
        <StatChip label={t("dashboard.atGrade")} value={k.pct_at_grade_level === null ? "—" : `${k.pct_at_grade_level}%`} tone="good" />
        <StatChip label={t("dashboard.unassessed")} value={k.unassessed} tone={k.unassessed ? "warn" : "default"} />
        <div className="col-span-2 grid md:col-span-1">
          <StatChip label={t("dashboard.meanWcpm")} value={k.mean_wcpm ?? "—"} />
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="min-w-0 rounded-2xl border bg-card p-4">
          <h2 className="mb-3 font-heading text-lg font-bold">{t("dashboard.distribution")}</h2>
          <DistributionChart d={d} />
        </section>
        <section className="min-w-0 rounded-2xl border bg-card p-4">
          <h2 className="mb-3 font-heading text-lg font-bold">{t("dashboard.movement")}</h2>
          {k.movement.compared ? <MovementChart d={d} /> : <p className="text-sm text-muted-foreground">{t("dashboard.noPrevious")}</p>}
        </section>
      </div>

      {d.units.length ? (
        <section className="space-y-2">
          <h2 className="font-heading text-lg font-bold">{t("dashboard.units")}</h2>
          {/* Phones: one tappable card per unit (the table would hide most columns off-screen). */}
          <ul className="space-y-2 md:hidden">
            {d.units.map((u) => (
              <li key={`${u.type}-${u.id}`}>
                <Link to={unitLink(u)} className="block space-y-2 rounded-2xl border bg-card p-4 active:bg-muted/50">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-heading text-base font-bold text-saffron">{bi(u.name)}</span>
                    <ChevronRightIcon className="size-5 shrink-0 text-muted-foreground" />
                  </div>
                  <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
                    <span>
                      <b className="text-foreground tabular-nums">{u.students_total}</b> {t("dashboard.students")}
                    </span>
                    <span>
                      <b className="text-foreground tabular-nums">{u.pct_assessed === null ? "—" : `${u.pct_assessed}%`}</b> {t("dashboard.assessed")}
                    </span>
                    <span>
                      <b className="text-foreground tabular-nums">{u.pct_at_grade_level === null ? "—" : `${u.pct_at_grade_level}%`}</b> {t("dashboard.atGrade")}
                    </span>
                  </div>
                  <StackedBar dist={u.distribution} ladder={d.ladder} colors={d.colors} total={u.assessed} />
                  <div className="text-xs text-muted-foreground tabular-nums">
                    {t("dashboard.movement")}: <span className="font-semibold text-mark-read">↑{u.movement.up}</span> · {u.movement.same} ·{" "}
                    <span className="font-semibold text-mark-skipped">↓{u.movement.down}</span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
          <div className="hidden overflow-x-auto rounded-2xl border bg-card md:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("dashboard.units")}</TableHead>
                  <TableHead className="text-right">{t("dashboard.students")}</TableHead>
                  <TableHead className="text-right">{t("dashboard.assessed")}</TableHead>
                  <TableHead className="text-right">{t("dashboard.atGrade")}</TableHead>
                  <TableHead className="min-w-48">{t("dashboard.distribution")}</TableHead>
                  <TableHead className="text-right">{t("dashboard.movement")}</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {d.units.map((u) => (
                  <TableRow key={`${u.type}-${u.id}`}>
                    <TableCell className="font-semibold">
                      <Link to={unitLink(u)} className="inline-flex items-center gap-1 text-saffron underline-offset-4 hover:underline">
                        {bi(u.name)} <ChevronRightIcon className="size-4" />
                      </Link>
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{u.students_total}</TableCell>
                    <TableCell className="text-right tabular-nums">{u.pct_assessed === null ? "—" : `${u.pct_assessed}%`}</TableCell>
                    <TableCell className="text-right tabular-nums">{u.pct_at_grade_level === null ? "—" : `${u.pct_at_grade_level}%`}</TableCell>
                    <TableCell>
                      <StackedBar dist={u.distribution} ladder={d.ladder} colors={d.colors} total={u.assessed} />
                    </TableCell>
                    <TableCell className="text-right text-xs tabular-nums">
                      <span className="text-mark-read">↑{u.movement.up}</span> · {u.movement.same} · <span className="text-mark-skipped">↓{u.movement.down}</span>
                    </TableCell>
                    <TableCell className="text-right">
                      <Button asChild variant="ghost" size="sm">
                        <Link to={unitLink(u)}>
                          {t("dashboard.open")} <ChevronRightIcon />
                        </Link>
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </section>
      ) : null}

      {d.scope.type === "classroom" ? (
        <section className="space-y-2">
          <h2 className="font-heading text-lg font-bold">{t("dashboard.children")}</h2>
          {d.children.length === 0 ? <EmptyState title={t("students.notAssessed")} /> : null}
          <ul className="divide-y rounded-2xl border bg-card md:hidden">
            {d.children.map((c) => (
              <li key={c.id}>
                <Link to={`/students/${c.id}`} className="flex items-start gap-3 px-4 py-3 active:bg-muted/50">
                  <span className="w-6 pt-0.5 text-sm text-muted-foreground tabular-nums">{c.roll_no}</span>
                  <span className="min-w-0 flex-1 space-y-1">
                    <span className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">{bi(c.name)}</span>
                      {c.level ? (
                        <LevelBadge level={c.level} size="sm" showEnglishLadder={lang === "en"} />
                      ) : (
                        <span className="text-xs text-muted-foreground">{t("students.notAssessed")}</span>
                      )}
                    </span>
                    <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground tabular-nums">
                      {c.level ? (
                        <>
                          <span>
                            {t("results.wcpm")} {c.wcpm ?? "—"}
                          </span>
                          <span>· {pct(c.accuracy)}</span>
                          <span className={cn("font-bold", c.delta && c.delta > 0 && "text-mark-read", c.delta && c.delta < 0 && "text-mark-skipped")}>
                            · {c.delta === null ? "—" : c.delta > 0 ? `+${c.delta}` : c.delta}
                          </span>
                          <span>· {formatDate(c.date, uiLang)}</span>
                        </>
                      ) : null}
                      <span className="inline-flex items-center gap-1">
                        {t("dashboard.expected")} <LevelBadge level={c.expected_level} size="sm" className="opacity-60" showEnglishLadder={lang === "en"} />
                      </span>
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
          <div className="hidden overflow-x-auto rounded-2xl border bg-card md:block">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("students.roll")}</TableHead>
                  <TableHead>{t("dashboard.children")}</TableHead>
                  <TableHead>{t("results.level")}</TableHead>
                  <TableHead>{t("dashboard.expected")}</TableHead>
                  <TableHead className="text-right">{t("results.wcpm")}</TableHead>
                  <TableHead className="text-right">{t("results.accuracy")}</TableHead>
                  <TableHead className="text-right">{t("dashboard.delta")}</TableHead>
                  <TableHead>{t("dashboard.lastAssessed")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {d.children.map((c) => (
                  <TableRow key={c.id}>
                    <TableCell className="tabular-nums">{c.roll_no}</TableCell>
                    <TableCell>
                      <Link to={`/students/${c.id}`} className="font-semibold hover:underline">
                        {bi(c.name)}
                      </Link>
                    </TableCell>
                    <TableCell>{c.level ? <LevelBadge level={c.level} size="sm" showEnglishLadder={lang === "en"} /> : <span className="text-xs text-muted-foreground">{t("students.notAssessed")}</span>}</TableCell>
                    <TableCell>
                      <LevelBadge level={c.expected_level} size="sm" className="opacity-60" showEnglishLadder={lang === "en"} />
                    </TableCell>
                    <TableCell className="text-right tabular-nums">{c.wcpm ?? "—"}</TableCell>
                    <TableCell className="text-right tabular-nums">{pct(c.accuracy)}</TableCell>
                    <TableCell className={cn("text-right font-bold tabular-nums", c.delta && c.delta > 0 && "text-mark-read", c.delta && c.delta < 0 && "text-mark-skipped")}>
                      {c.delta === null ? "—" : c.delta > 0 ? `+${c.delta}` : c.delta}
                    </TableCell>
                    <TableCell className="text-xs text-muted-foreground">{formatDate(c.date, uiLang)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </section>
      ) : null}
    </div>
  )
}

function StackedBar({ dist, ladder, colors, total }: { dist: Record<string, number>; ladder: string[]; colors: Record<string, string>; total: number }) {
  return (
    <div className="flex h-3 w-full overflow-hidden rounded-full bg-muted" role="img">
      {ladder.map((l) =>
        dist[l] ? <div key={l} style={{ width: `${(100 * dist[l]) / Math.max(1, total)}%`, backgroundColor: levelColor(l, colors) }} title={`${l}: ${dist[l]}`} /> : null,
      )}
    </div>
  )
}

function DistributionChart({ d }: { d: DashboardSummary }) {
  const bi = useBi()
  const { t } = useTranslation()
  const { data: meta } = useMeta()
  const yAxisWidth = typeof window !== "undefined" && window.innerWidth < 640 ? 84 : 104
  const data: { level: string; label: string; count: number }[] = d.ladder.map((l) => ({
    level: l,
    label: meta ? bi(meta.levels[l].label) : l,
    count: d.kpis.distribution[l] ?? 0,
  }))
  data.push({ level: "unassessed", label: t("dashboard.unassessed"), count: d.kpis.distribution.unassessed ?? 0 })
  return (
    <ChartContainer config={{ count: { label: t("dashboard.students") } }} className="h-56 w-full">
      <BarChart data={data} layout="vertical" margin={{ left: 0, right: 12 }}>
        <CartesianGrid horizontal={false} strokeDasharray="3 3" />
        <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
        <YAxis type="category" dataKey="label" width={yAxisWidth} tick={{ fontSize: 11 }} />
        <Tooltip cursor={{ fill: "var(--muted)" }} />
        <Bar dataKey="count" radius={[0, 8, 8, 0]}>
          {data.map((row) => (
            <Cell key={row.level} fill={row.level === "unassessed" ? "#cbd5e1" : levelColor(row.level, d.colors)} />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}

function MovementChart({ d }: { d: DashboardSummary }) {
  const { t } = useTranslation()
  const m = d.kpis.movement
  const data = [
    { name: t("dashboard.up"), value: m.up, fill: "var(--mark-read)" },
    { name: t("dashboard.same"), value: m.same, fill: "var(--mark-not-reached)" },
    { name: t("dashboard.down"), value: m.down, fill: "var(--mark-skipped)" },
  ]
  return (
    <ChartContainer config={{ value: { label: t("dashboard.children") } }} className="h-56 w-full">
      <BarChart data={data} margin={{ left: 0, right: 12 }}>
        <CartesianGrid vertical={false} strokeDasharray="3 3" />
        <XAxis dataKey="name" tick={{ fontSize: 12 }} />
        <YAxis allowDecimals={false} width={32} tick={{ fontSize: 11 }} />
        <Tooltip cursor={{ fill: "var(--muted)" }} />
        <Bar dataKey="value" name={t("dashboard.children")} radius={[8, 8, 0, 0]}>
          {data.map((row) => (
            <Cell key={row.name} fill={row.fill} />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}
