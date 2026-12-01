/** API types mirrored from backend/app/serializers.py. */

export type Lang = "te" | "en"
export type Bilingual = { te: string; en: string }
export type Level = "beginner" | "letter" | "word" | "sentence" | "paragraph" | "story"
export type Mode = "item_check" | "word_list" | "oral_reading"
/** Difficulty of a passage within its level (passage choice only; scoring stays per level). */
export type Difficulty = "low" | "medium" | "high"
export const DIFFICULTIES: Difficulty[] = ["low", "medium", "high"]
export type Mark = "read" | "substituted" | "mispronounced" | "skipped" | "not_reached" | "uncertain"
export type AssessmentStatus =
  | "draft"
  | "queued"
  | "aligning"
  | "transcribing"
  | "scoring"
  | "done"
  | "failed"
  | "needs_rerecord"

export interface Persona {
  id: number
  name: Bilingual
  role: "teacher" | "hm" | "meo" | "deo" | "admin"
  title: Bilingual
  scope: { type: string; id: number | null }
  demo_mode?: boolean
}

export interface LevelMeta {
  order: number
  mode: Mode | null
  color: string
  label: Bilingual
  label_en_ladder: string
  description: Bilingual
}

export interface ContentMeta {
  rules_version: string
  ladder: Level[]
  levels: Record<Level, LevelMeta>
  pass_criteria: Record<Lang, Record<string, { accuracy_min: number; wcpm_min: number | null }>>
  grade_expectations: Record<string, Level>
  difficulties: Record<Difficulty, { order: number; label: Bilingual }>
  protocol: {
    recording: { max_seconds: number; item_check_max_seconds: number; countdown_warning_at: number }
    max_readings_per_session: number
  }
  groups: Record<string, Bilingual>
  patterns: Record<Lang, { id: string; label: Bilingual; tip: Bilingual }[]>
  marks: Mark[]
}

export interface School {
  id: number
  name: Bilingual
  udise_code: string | null
  mandal_id: number
}

export interface Classroom {
  id: number
  grade: number
  section: string
  label: string
  school_id: number
  school: School | null
  student_count?: number
}

export interface LatestByLang {
  level: Level
  wcpm: number | null
  accuracy: number | null
  date: string | null
  assessment_id: number
}

export interface Student {
  id: number
  name: Bilingual
  gender: string | null
  roll_no: number | null
  udise_id: string | null
  classroom_id: number
  classroom: Classroom | null
  latest: Partial<Record<Lang, LatestByLang>>
}

export interface PassageToken {
  index: number
  surface: string
  norm: string
  units: string[]
  sentence: number
}

export interface Passage {
  id: number
  slug: string
  lang: Lang
  level: Level
  difficulty: Difficulty
  mode: Mode
  title: string
  text: string
  items: string[]
  word_count: number
  sentences: number[][]
  metrics: Record<string, unknown> & { validation_ok?: boolean; violations?: string[] }
  status: "seed" | "approved" | "custom" | "archived"
  source: string
  topic: string
  grade_hint: number | null
  rules_version: string
  created_at: string | null
  tokens?: PassageToken[]
}

export interface WordResult {
  index: number
  expected: string
  heard: string | null
  mark: Mark
  start: number | null
  end: number | null
  score: number | null
  source: "model" | "teacher"
  detail: Record<string, unknown>
}

export interface Activity {
  id: string
  title: Bilingual
  minutes: number
  steps: Record<string, string[]>
}

export interface PatternHit {
  id: string
  count: number
  label: Bilingual
  description: Bilingual
  tip: Bilingual
  drill_key: string
  examples: { expected: string; heard: string; index: number }[]
}

export interface AssessmentResult {
  words_total: number
  words_attempted: number
  words_correct: number
  wcpm: number | null
  accuracy: number | null
  passed: boolean
  level: Level
  final_level: Level
  level_label: Bilingual
  level_color: string
  suggestion: "up" | "down" | null
  teacher_override_level: Level | null
  override_reason: string | null
  tarl_group: string
  group_label: Bilingual
  activity: Activity
  patterns: PatternHit[]
  quality: Record<string, number | string | boolean>
  provenance: Record<string, unknown>
  latencies: Record<string, number>
  previous_level: Level | null
  improved: boolean | null
}

export interface Assessment {
  id: number
  student: Student | null
  passage: Passage | null
  cycle_id: number | null
  lang: Lang
  level_attempted: Level
  mode: Mode
  consent: boolean
  research_consent: boolean
  status: AssessmentStatus
  progress: string
  error: string | null
  audio_available: boolean
  audio_duration_s: number | null
  audio_expires_at: string | null
  read_duration_s: number | null
  parent_assessment_id: number | null
  created_at: string | null
  finished_at: string | null
  result: AssessmentResult | null
  next_passage_id: number | null
  words?: WordResult[]
}

export interface Suggestion {
  level: Level
  reason: "history" | "grade"
  previous_level: Level | null
  passages: Passage[]
  passage_id: number | null
}

export interface SheetData {
  lang: Lang
  title: Bilingual
  child_name: Bilingual
  class_label: string
  school_name: Bilingual
  date: string
  level: Level
  level_label: Bilingual
  level_color: string
  group_label: Bilingual
  activity: Activity
  stats: { wcpm: number | null; accuracy: number | null; words_correct: number; words_attempted: number }
  error_words: { expected: string; heard: string | null; mark: Mark }[]
  drills: { pattern_id: string; label: Bilingual; tip: Bilingual; items: string[] }[]
  reread: string
  reread_title: string
  sections: Record<string, Bilingual>
  parent_note: Bilingual
  patterns: PatternHit[]
}

export interface Cycle {
  id: number
  name: string
  starts_on: string | null
  ends_on: string | null
  is_current: boolean
}

export interface UnitSummary {
  type: "district" | "mandal" | "school" | "classroom"
  id: number
  name: Bilingual
  students_total: number
  assessed: number
  unassessed: number
  at_grade_level: number
  pct_at_grade_level: number | null
  pct_assessed: number | null
  mean_wcpm: number | null
  distribution: Record<string, number>
  movement: { up: number; same: number; down: number; compared: number }
}

export interface DashboardChild {
  id: number
  name: Bilingual
  roll_no: number | null
  level: Level | null
  wcpm: number | null
  accuracy: number | null
  date: string | null
  assessment_id: number | null
  previous_level: Level | null
  delta: number | null
  expected_level: Level
}

export interface DashboardSummary {
  scope: { type: string; id: number | null }
  breadcrumb: { type: string; id: number | null; name: Bilingual; in_scope?: boolean }[]
  lang: Lang
  cycle: Cycle | null
  previous_cycle: Cycle | null
  kpis: Omit<UnitSummary, "type" | "id" | "name">
  units: UnitSummary[]
  children: DashboardChild[]
  movement_matrix: Record<string, Record<string, number>>
  ladder: Level[]
  colors: Record<Level, string>
  demo_data: boolean
}

export interface OrgTree {
  scope: { type: string; id: number | null }
  districts: {
    type: "district"
    id: number
    name: Bilingual
    mandals: {
      type: "mandal"
      id: number
      name: Bilingual
      schools: { type: "school"; id: number; name: Bilingual; classrooms: Classroom[] }[]
    }[]
  }[]
}

export interface SpeechStatus {
  profile: string
  profiles: string[]
  asr_enabled: boolean
  aligner: string
  asr: Record<string, string>
  providers: Record<string, { name: string; kind: string; model: string; loaded: boolean; device: string }>
  queue: { pending: number; in_flight: number[] }
}

export interface PrivacyInfo {
  on_device: boolean
  hosted_services: string[]
  audio_retention_days: number
  research_consent_retains_audio: boolean
  models: SpeechStatus["providers"]
  profile: string
  statement: Bilingual
}
