import { lazy, Suspense } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router"

import { AppShell } from "@/components/layout/AppShell"
import { Loading } from "@/components/States"
import { AssessNewPage } from "@/pages/AssessNewPage"
import { AssessStartPage } from "@/pages/AssessStartPage"
import { AssessmentPage } from "@/pages/AssessmentPage"
import { ClassesPage } from "@/pages/ClassesPage"
import { ClassStudentsPage } from "@/pages/ClassStudentsPage"
import { HomePage } from "@/pages/HomePage"
import { LoginPage } from "@/pages/LoginPage"
import { MePage } from "@/pages/MePage"
import { PinPage } from "@/pages/PinPage"
import { StudentPage } from "@/pages/StudentPage"

// Heavy routes (charts, passage editor) are code-split so the teacher flow stays light on 3G.
const DashboardPage = lazy(() => import("@/pages/DashboardPage").then((m) => ({ default: m.DashboardPage })))
const PassagesPage = lazy(() => import("@/pages/PassagesPage").then((m) => ({ default: m.PassagesPage })))
const SheetPage = lazy(() => import("@/pages/SheetPage").then((m) => ({ default: m.SheetPage })))

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<Loading className="min-h-dvh" />}>
        <Routes>
          <Route path="/pin" element={<PinPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route element={<AppShell />}>
            <Route index element={<HomePage />} />
            <Route path="classes" element={<ClassesPage />} />
            <Route path="classes/:classroomId" element={<ClassStudentsPage />} />
            <Route path="students/:studentId" element={<StudentPage />} />
            <Route path="assess" element={<AssessStartPage />} />
            <Route path="assess/new" element={<AssessNewPage />} />
            <Route path="assessments/:assessmentId" element={<AssessmentPage />} />
            <Route path="assessments/:assessmentId/sheet" element={<SheetPage />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="passages" element={<PassagesPage />} />
            <Route path="me" element={<MePage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
