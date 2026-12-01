import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { api, ApiError, qs } from "@/lib/api"
import type {
  Assessment,
  Classroom,
  ContentMeta,
  Cycle,
  DashboardSummary,
  Difficulty,
  Lang,
  OrgTree,
  Passage,
  Persona,
  PrivacyInfo,
  SheetData,
  SpeechStatus,
  Student,
  Suggestion,
} from "@/lib/types"

export const keys = {
  me: ["me"] as const,
  meta: ["meta"] as const,
  personas: ["personas"] as const,
  classrooms: ["classrooms"] as const,
  orgTree: ["orgTree"] as const,
  classStudents: (id: number) => ["classStudents", id] as const,
  student: (id: number) => ["student", id] as const,
  passages: (params: Record<string, string | undefined>) => ["passages", params] as const,
  passage: (id: number) => ["passage", id] as const,
  assessment: (id: number) => ["assessment", id] as const,
  suggest: (studentId: number, lang: Lang) => ["suggest", studentId, lang] as const,
  sheet: (id: number) => ["sheet", id] as const,
  dashboard: (params: Record<string, string | number | undefined>) => ["dashboard", params] as const,
  cycles: ["cycles"] as const,
  speech: ["speech"] as const,
  privacy: ["privacy"] as const,
}

export function useMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: () => api.get<Persona>("/api/auth/me"),
    retry: (count, err) => !(err instanceof ApiError && err.status === 401) && count < 2,
    staleTime: 60_000,
  })
}

export function useMeta() {
  return useQuery({ queryKey: keys.meta, queryFn: () => api.get<ContentMeta>("/api/content/meta"), staleTime: Infinity })
}

export function usePersonas(enabled = true) {
  return useQuery({ queryKey: keys.personas, queryFn: () => api.get<Persona[]>("/api/auth/personas"), enabled })
}

export function useClassrooms() {
  return useQuery({ queryKey: keys.classrooms, queryFn: () => api.get<Classroom[]>("/api/classrooms") })
}

export function useOrgTree() {
  return useQuery({ queryKey: keys.orgTree, queryFn: () => api.get<OrgTree>("/api/orgs/tree") })
}

export function useClassStudents(classroomId: number | null) {
  return useQuery({
    queryKey: keys.classStudents(classroomId ?? 0),
    queryFn: () => api.get<{ classroom: Classroom; students: Student[] }>(`/api/classrooms/${classroomId}/students`),
    enabled: classroomId !== null,
  })
}

export function useStudent(studentId: number | null) {
  return useQuery({
    queryKey: keys.student(studentId ?? 0),
    queryFn: () =>
      api.get<{ student: Student; history: Assessment[]; suggested: Record<Lang, Suggestion> }>(
        `/api/students/${studentId}`,
      ),
    enabled: studentId !== null,
  })
}

export function usePassages(params: { lang?: Lang; level?: string; difficulty?: Difficulty; status?: string; include_archived?: boolean }) {
  const p = Object.fromEntries(Object.entries(params).map(([k, v]) => [k, v === undefined ? undefined : String(v)]))
  return useQuery({ queryKey: keys.passages(p), queryFn: () => api.get<Passage[]>(`/api/passages${qs(params)}`) })
}

export function usePassage(id: number | null) {
  return useQuery({
    queryKey: keys.passage(id ?? 0),
    queryFn: () => api.get<Passage>(`/api/passages/${id}`),
    enabled: id !== null,
  })
}

export function useSuggest(studentId: number | null, lang: Lang | null) {
  return useQuery({
    queryKey: keys.suggest(studentId ?? 0, lang ?? "te"),
    queryFn: () => api.get<Suggestion>(`/api/assessments/suggest${qs({ student_id: studentId, lang })}`),
    enabled: studentId !== null && lang !== null,
  })
}

const ACTIVE = new Set(["queued", "aligning", "transcribing", "scoring"])

export function useAssessment(id: number | null) {
  return useQuery({
    queryKey: keys.assessment(id ?? 0),
    queryFn: () => api.get<Assessment>(`/api/assessments/${id}`),
    enabled: id !== null,
    refetchInterval: (query) => (query.state.data && ACTIVE.has(query.state.data.status) ? 1000 : false),
  })
}

export function useSheet(id: number | null, enabled = true) {
  return useQuery({
    queryKey: keys.sheet(id ?? 0),
    queryFn: () => api.get<SheetData>(`/api/assessments/${id}/sheet`),
    enabled: id !== null && enabled,
  })
}

export function useDashboard(params: { scope_type?: string; scope_id?: number; cycle_id?: number; lang: Lang }, enabled = true) {
  return useQuery({
    queryKey: keys.dashboard(params),
    queryFn: () => api.get<DashboardSummary>(`/api/dashboard/summary${qs(params)}`),
    enabled,
  })
}

export function useCycles() {
  return useQuery({ queryKey: keys.cycles, queryFn: () => api.get<Cycle[]>("/api/cycles") })
}

export function useSpeechStatus(enabled = true) {
  return useQuery({ queryKey: keys.speech, queryFn: () => api.get<SpeechStatus>("/api/speech/status"), enabled })
}

export function usePrivacy(enabled = true) {
  return useQuery({ queryKey: keys.privacy, queryFn: () => api.get<PrivacyInfo>("/api/privacy"), enabled })
}

export function useCreateAssessment() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (form: FormData) => api.post<Assessment>("/api/assessments", form),
    onSuccess: (a) => {
      qc.setQueryData(keys.assessment(a.id), a)
      if (a.student) void qc.invalidateQueries({ queryKey: keys.student(a.student.id) })
    },
  })
}

export function useSubmitItemMarks(id: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (marks: string[]) => api.post<Assessment>(`/api/assessments/${id}/items`, { marks }),
    onSuccess: (a) => qc.setQueryData(keys.assessment(a.id), a),
  })
}

export function useOverride(id: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { level: string; reason: string }) => api.post<Assessment>(`/api/assessments/${id}/override`, body),
    onSuccess: (a) => {
      qc.setQueryData(keys.assessment(a.id), a)
      void qc.invalidateQueries({ queryKey: keys.sheet(a.id) })
    },
  })
}

export function useLogin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (userId: number) => api.post<Persona>(`/api/auth/login/${userId}`),
    onSuccess: (me) => {
      qc.setQueryData(keys.me, me)
      void qc.invalidateQueries()
    },
  })
}

export function useLogout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<{ ok: boolean }>("/api/auth/logout"),
    onSuccess: () => qc.clear(),
  })
}

export function useEnterPin() {
  return useMutation({ mutationFn: (pin: string) => api.post<{ ok: boolean }>("/api/auth/pin", { pin }) })
}

export function useSavePassage() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, body }: { id?: number; body: Record<string, unknown> }) =>
      id ? api.put<Passage>(`/api/passages/${id}`, body) : api.post<Passage>("/api/passages", body),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["passages"] }),
  })
}

export function useArchivePassage() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api.post<Passage>(`/api/passages/${id}/archive`),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["passages"] }),
  })
}

export function useWarmup() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<{ ok: boolean; timings: Record<string, number> }>("/api/speech/warmup"),
    onSuccess: () => void qc.invalidateQueries({ queryKey: keys.speech }),
  })
}
