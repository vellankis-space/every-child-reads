import { ChevronRightIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Link } from "react-router"

import { useClassrooms } from "@/api/hooks"
import { EmptyState, ErrorState, Loading } from "@/components/States"
import { useBi } from "@/lib/i18n-helpers"

export function ClassesPage({ hideTitle = false }: { hideTitle?: boolean }) {
  const { t } = useTranslation()
  const bi = useBi()
  const q = useClassrooms()
  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  const rows = q.data ?? []
  const bySchool = new Map<number, typeof rows>()
  for (const c of rows) bySchool.set(c.school_id, [...(bySchool.get(c.school_id) ?? []), c])
  return (
    <div className="space-y-5">
      {!hideTitle ? <h1 className="font-heading text-2xl font-extrabold">{t("classes.title")}</h1> : null}
      {rows.length === 0 ? <EmptyState title={t("classes.noClasses")} /> : null}
      {[...bySchool.entries()].map(([schoolId, list]) => (
        <section key={schoolId} className="space-y-2">
          <h2 className="text-sm font-bold text-muted-foreground">{bi(list[0].school?.name)}</h2>
          <ul className="divide-y rounded-2xl border bg-card">
            {list.map((c) => (
              <li key={c.id}>
                <Link to={`/classes/${c.id}`} className="flex items-center gap-3 px-4 py-3 hover:bg-muted/50">
                  <span className="flex size-10 items-center justify-center rounded-xl bg-secondary font-heading text-lg font-extrabold text-secondary-foreground">
                    {c.grade}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block font-semibold">{c.label}</span>
                    <span className="block text-xs text-muted-foreground">{t("classes.students", { count: c.student_count ?? 0 })}</span>
                  </span>
                  <ChevronRightIcon className="size-5 text-muted-foreground" />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
