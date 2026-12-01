import { useTranslation } from "react-i18next"
import { Navigate, useSearchParams } from "react-router"

import { useClassrooms } from "@/api/hooks"
import { ErrorState, Loading } from "@/components/States"
import { ClassStudentsPage } from "./ClassStudentsPage"
import { ClassesPage } from "./ClassesPage"

/** /assess entry: a teacher with one class sees its student list directly while keeping the Assess tab active. */
export function AssessStartPage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const q = useClassrooms()
  const requested = params.get("classroom")
  if (requested) return <Navigate to={`/classes/${requested}`} replace />
  if (q.isLoading) return <Loading />
  if (q.error) return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (q.data && q.data.length === 1) return <ClassStudentsPage classroomId={q.data[0].id} hideBack />
  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-heading text-2xl font-extrabold">{t("nav.assess")}</h1>
        <p className="text-sm text-muted-foreground">{t("home.pickClass")}</p>
      </div>
      <ClassesPage hideTitle />
    </div>
  )
}

export { ClassStudentsPage }
