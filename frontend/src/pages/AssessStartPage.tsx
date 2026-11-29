import { useTranslation } from "react-i18next"
import { Navigate, useSearchParams } from "react-router"

import { useClassrooms } from "@/api/hooks"
import { ErrorState, Loading } from "@/components/States"
import { ClassStudentsPage } from "./ClassStudentsPage"
import { ClassesPage } from "./ClassesPage"

/** /assess entry: a teacher with one class jumps straight to its student list. */
export function AssessStartPage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const q = useClassrooms()
  const requested = params.get("classroom")
  if (requested) return <Navigate to={`/classes/${requested}`} replace />
  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (q.data && q.data.length === 1) return <Navigate to={`/classes/${q.data[0].id}`} replace />
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">{t("home.pickClass")}</p>
      <ClassesPage />
    </div>
  )
}

export { ClassStudentsPage }
