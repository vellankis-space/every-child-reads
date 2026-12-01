import { ArrowLeftIcon, MicIcon, SearchIcon } from "lucide-react"
import { useState } from "react"
import { useTranslation } from "react-i18next"
import { Link, useLocation, useParams } from "react-router"

import { useClassStudents } from "@/api/hooks"
import { LevelBadge } from "@/components/LevelBadge"
import { EmptyState, ErrorState, Loading } from "@/components/States"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useBi } from "@/lib/i18n-helpers"

export function ClassStudentsPage({ classroomId: propId, hideBack = false }: { classroomId?: number; hideBack?: boolean }) {
  const { t } = useTranslation()
  const bi = useBi()
  const location = useLocation() as { state?: { from?: string } }
  const { classroomId } = useParams()
  const id = propId ?? Number(classroomId)
  const backTo = location.state?.from ?? "/classes"
  const q = useClassStudents(Number.isFinite(id) ? id : null)
  const [search, setSearch] = useState("")

  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data) return null
  const { classroom, students } = q.data
  const needle = search.trim().toLowerCase()
  const list = needle ? students.filter((s) => `${s.name.te} ${s.name.en} ${s.roll_no ?? ""}`.toLowerCase().includes(needle)) : students

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        {!hideBack ? (
          <Button asChild variant="ghost" size="icon" aria-label={t("common.back")}>
            <Link to={backTo}>
              <ArrowLeftIcon />
            </Link>
          </Button>
        ) : null}
        <div className="min-w-0 flex-1">
          <h1 className="font-heading text-2xl font-extrabold">{classroom.label}</h1>
          <p className="truncate text-sm text-muted-foreground">
            {bi(classroom.school?.name)} · {t("classes.students", { count: students.length })}
          </p>
        </div>
      </div>
      <div className="relative">
        <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t("common.search")} className="h-11 pl-9" aria-label={t("common.search")} />
      </div>
      {list.length === 0 ? <EmptyState title={t("students.notAssessed")} /> : null}
      <ul className="divide-y rounded-2xl border bg-card">
        {list.map((s) => (
          <li key={s.id} className="flex items-center gap-3 px-3 py-2.5">
            <span className="w-7 shrink-0 text-center text-sm tabular-nums text-muted-foreground">{s.roll_no}</span>
            <Link to={`/students/${s.id}`} className="min-w-0 flex-1">
              <span className="block font-semibold leading-snug">{bi(s.name)}</span>
              {/* Each "language: level" pair wraps as one unit so rows stay even on narrow phones. */}
              <span className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs">
                <span className="inline-flex items-center gap-1 whitespace-nowrap">
                  <span className="text-muted-foreground">{t("students.lastTe")}:</span>
                  {s.latest.te ? <LevelBadge level={s.latest.te.level} size="sm" /> : <span className="text-muted-foreground">—</span>}
                </span>
                <span className="inline-flex items-center gap-1 whitespace-nowrap">
                  <span className="text-muted-foreground">{t("students.lastEn")}:</span>
                  {s.latest.en ? <LevelBadge level={s.latest.en.level} size="sm" showEnglishLadder /> : <span className="text-muted-foreground">—</span>}
                </span>
              </span>
            </Link>
            <Button asChild size="lg" className="h-11 rounded-xl px-3 max-sm:w-11 max-sm:px-0">
              <Link to={`/assess/new?student=${s.id}`} aria-label={`${t("students.assess")} ${bi(s.name)}`}>
                <MicIcon /> <span className="max-sm:hidden">{t("students.assess")}</span>
              </Link>
            </Button>
          </li>
        ))}
      </ul>
    </div>
  )
}
