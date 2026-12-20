/** Shapes returned by the FastAPI backend. Shared by web and (later) mobile. */

export type Level = "beginner" | "intermediate" | "advanced";

export interface User {
  id: string;
  email: string;
  full_name: string;
  initials: string;
  role: "student" | "admin" | string;
  is_verified: boolean;
  preferred_language: string;
  preferred_level: Level | string;
  preferred_style?: string | null;
  default_time_budget_min: number;
  grade?: string | null;
  board?: string | null;
  avatar_color: string;
  avatar_url?: string | null;
  avatar_choice?: string | null;
  mentor_name?: string | null;
  mentor_email?: string | null;
  mentor_teacher_id?: string | null;
  teaching?: Array<{ board: "CBSE" | "ICSE"; grade: string; subject: string }>;
  class_teacher_of?: string[];
  created_at: string;
  last_login_at?: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export type LessonStatus = "created" | "planned" | "in_progress" | "completed" | "escalated" | "abandoned";

export interface Escalation {
  id: string;
  lesson_id: string;
  node_id: string;
  concept: string;
  status: "open" | "continued" | "resolved" | "skipped" | "closed";
  reason?: string | null;
  resolution?: string | null;
  mentor_notified: boolean;
  opened_at: string;
  continued_at?: string | null;
  closed_at?: string | null;
}

export interface Lesson {
  id: string;
  title: string;
  source: "topic" | "document";
  topic?: string | null;
  status: LessonStatus;
  level: Level;
  language: string;
  node_count: number;
  nodes_completed: number;
  progress_pct: number;
  score_pct: number | null;
  watch_minutes: number;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
  escalation: Escalation | null;
  needs_review: Array<{ node_id: string; concept: string }>;
  relearning?: string | null;
  skill_concept_id?: string | null;
  syllabus_topic_id?: string | null;
  subject?: string | null;
  skill_goal_id?: string | null;
  difficulty?: number | null;
  difficulty_log?: Array<{ from: number; to: number; reason: string; at: string }>;
  review_pending: boolean;
  to_review: number;
}

export interface QA {
  id: string;
  question_text: string;
  question_type: string;
  options: string[];
  expected_concept: string | null;
  raw_answer: string | null;
  correct: boolean | null;
  partial_credit: number;
  feedback_text: string | null;
  misconception_tag?: string | null;
  adaptation_action?: string | null;
  asked_at: string;
}

export interface Citation {
  source_title?: string;
  excerpt?: string;
  section_title?: string | null;
  page_or_slide?: number | null;
  chunk_count?: number;
  risk_level?: string;
}

export interface LessonNode {
  node_id: string;
  position: number;
  concept: string;
  depth: string;
  est_minutes: number;
  status: string;
  attempts: number;
  mastery_score: number;
  times_reexplained: number;
  script_text: string | null;
  notes: { key_points?: string[]; example?: string | null } | null;
  video_url: string | null;
  captions_url: string | null;
  duration_sec: number;
  citation: Citation | null;
  review_note: string | null;
  checkpoints: Array<{ index: number; at_sec: number }>;
  interactions: QA[];
}

export interface LessonDetail extends Lesson {
  nodes: LessonNode[];
  report: {
    score_pct: number;
    strong_areas: string[];
    weak_areas: string[];
    recommended_next: string[];
    narrative_feedback: string;
    created_at: string;
  } | null;
  escalations: Escalation[];
  constraints: { level: string; language: string; time_budget_min: number; style?: string | null };
}

export interface LessonList {
  lessons: Lesson[];
  count: number;
  total: number;
  offset: number;
  has_more: boolean;
}

export interface Dashboard {
  learner: { full_name: string; initials: string; avatar_color: string; member_since: string };
  stats: {
    lessons_started: number;
    lessons_completed: number;
    lessons_in_progress: number;
    lessons_paused?: number;
    average_score_pct: number;
    accuracy_pct: number;
    total_questions: number;
    correct_questions: number;
    learning_minutes: number;
    streak_days: number;
    longest_streak: number;
    concepts_mastered: number;
    concepts_to_review: number;
  };
  strong_concepts: string[];
  weak_concepts: string[];
  resume_lesson: Lesson | null;
  needs_attention: Array<{
    kind: "paused" | "review";
    lesson_id: string;
    lesson_title: string;
    concept: string;
    node_id?: string;
    since?: string;
  }>;
  recent_lessons: Lesson[];
  score_trend: Array<{ lesson_id: string; score_pct: number; date: string }>;
  activity_calendar: Array<{ date: string; count: number }>;
}

export interface Analytics {
  accuracy_trend: Array<{ date: string; accuracy_pct: number; questions: number }>;
  concept_strength: Array<{ concept: string; mastery_pct: number; attempts: number; reexplains: number }>;
  weakest: Array<{ concept: string; mastery_pct: number }>;
  strongest: Array<{ concept: string; mastery_pct: number }>;
  misconceptions: Array<{ tag: string; count: number }>;
  time_on_task: Array<{ date: string; minutes: number }>;
  response_time: { average_sec: number; samples: number };
  totals: { lessons: number; completed: number; questions: number; correct: number; learning_minutes: number };
}

export interface DocumentInfo {
  document_id: string;
  filename: string;
  size_bytes: number;
  status: string;
  chunk_count: number;
  chapters: string[];
  key_terms: string[];
  created_at?: string;
}

export interface PracticeQuestion {
  interaction_id: string;
  node_id: string;
  concept: string;
  question_text: string;
  type: string;
  options: string[];
  your_lesson_answer: string | null;
  lesson_correct: boolean | null;
  needs_practice: boolean;
  /** Practice Lab: freshly generated for a weak spot, at this level. */
  generated?: boolean;
  difficulty?: number | null;
  target?: string | null;
  last_practice: { correct: boolean; answer: string; answered_at: string } | null;
}
export interface PracticeSet { lesson_id: string; title: string; questions: PracticeQuestion[] }
export interface PracticeResult { correct: boolean; feedback_text: string; model_answer: string }

export interface SavedNote {
  node_id: string; concept: string; depth?: string; est_minutes?: number; status?: string;
  key_points: string[]; example?: string | null; script_text?: string | null; citation?: Citation | null;
}

/* -- live classroom protocol (WebSocket) ----------------------------------- */

export interface Checkpoint { index: number; at_sec: number }

export interface VideoSegment {
  node_id: string;
  title: string;
  script_text: string;
  video_url: string | null;
  captions_url?: string | null;
  duration_sec: number;
  checkpoints?: Checkpoint[];
  passed?: number[];
  replay?: boolean;
}

export interface InteractionEvent {
  interaction_id: string;
  node_id: string;
  checkpoint_index?: number;
  question_text: string;
  type: string;
  options: string[];
}

export interface EvaluationEvent {
  interaction_id?: string;
  node_id: string;
  correct: boolean;
  partial_credit: number;
  feedback_text: string;
  misconception_tag?: string | null;
}

export interface ProgressNode {
  node_id: string;
  concept: string;
  status: string;
  mastery_score: number;
  attempts: number;
  checkpoint_question: boolean;
  video_url: string | null;
}

/* -- admin ----------------------------------------------------------------- */

export interface AdminOverview {
  learners: number;
  active_today: number;
  lessons: number;
  completed: number;
  live_now: number;
  open_escalations: number;
  questions_answered: number;
  accuracy_pct: number;
  avg_score_pct: number;
  escalations_total: number;
  funnel: { concepts_checked: number; first_time: number; rescued: number; still_stuck: number; needed_human: number };
  daily: Array<{ date: string; lessons: number; questions: number; learners: number; right: number; wrong: number; rescued: number; escalations: number; completed: number; started: number }>;
}
export interface AdminLive {
  sessions: Array<{
    lesson_id: string; title: string; learner: string; concept: string | null;
    fsm_state: string; progress_pct: number; connected_for_sec: number;
  }>;
}
export interface AdminEscalations {
  escalations: Array<Escalation & {
    learner: string; learner_email: string; lesson_title: string;
    last_question?: string | null; last_answer?: string | null; wrong_answers: number;
    minutes_open: number; needs_mentor: boolean; learner_moved_on: boolean;
  }>;
  counts: Record<string, number>;
}
export interface AdminStaff {
  staff: Array<Pick<User, "id" | "full_name" | "email" | "avatar_color" | "avatar_url"> & { role: "admin" | "teacher"; created_at: string }>;
}
export interface AdminInsights {
  hardest_concepts: Array<{ concept: string; attempts: number; accuracy_pct: number; learners: number }>;
  missed_questions: Array<{ question: string; concept: string; asked: number; wrong_pct: number }>;
  misconceptions: Array<{ tag: string; count: number }>;
  attempts_to_mastery: number;
  adaptation_mix: Record<string, number>;
}
export interface AdminQuality {
  grounding: Record<string, number>;
  llm: { live: boolean; model: string; cooldown_active: boolean; cooldown_remaining_sec: number; fallback?: string | null };
  script_words_vs_target: number | null;
  explanations: number;
  questions_by_type: Record<string, number>;
}
export interface AdminPipeline {
  renders: { total: number; avg_video_sec: number; failed: number };
  memory_mb: number | null;
  uptime_sec: number;
  events_last_hour: Record<string, number>;
  reconnects_today: number;
}
export interface SafetyItem {
  id: string;
  surface: "lesson_topic" | "document" | "learner_message" | "llm_output" | "doubt";
  action: "block" | "review" | "support" | "allow_flagged";
  status: "pending" | "blocked" | "flagged" | "approved" | "rejected";
  category: string | null; severity: string | null; text: string;
  decision: { layer?: string; probability?: number; rationale?: string; pii?: string[] };
  lesson_id: string | null; document_id: string | null;
  learner: string; learner_email: string; reviewer_note: string | null;
  created_at: string | null; reviewed_at: string | null;
}
export interface AdminSafety {
  items: SafetyItem[];
  counts: Record<string, number>;
}

export interface AdminLearners {
  learners: Array<{
    id: string; full_name: string; email: string; avatar_color: string; avatar_url?: string | null;
    lessons: number; completed: number; accuracy_pct: number; last_active: string | null; open_escalations: number;
  }>;
}
export interface AdminLearnerDetail {
  learner: AdminLearners["learners"][number] & { grade?: string | null; created_at: string };
  lessons: Lesson[];
  strong_concepts: string[];
  weak_concepts: string[];
  escalations: Escalation[];
  practice_attempts: number;
  profile?: StudentProfile;
}
export interface StudentProfile {
  board: string | null; grade: string | null; language: string; level: string;
  verified: boolean; active: boolean; joined: string | null; last_login: string | null;
  class_teacher: { id: string; name: string; email: string } | null;
  teachers: Array<{ subject: string; teacher: string; teacher_id: string }>;
  syllabus_pct: number;
  subjects: Array<{ name: string; done: number; total: number }>;
  doubts: { total: number; waiting: number; resolved: number };
  tests: { taken: number; avg_pct: number | null };
}
export interface StaffMember {
  id: string; full_name: string; email: string; avatar_color: string; avatar_url?: string | null;
  role: "admin" | "teacher"; verified: boolean; active: boolean; language: string;
  joined: string | null; last_login: string | null;
  teaching?: Array<{ board: string; grade: string; subject: string }>;
  class_teacher_of?: string[];
  students?: number; mentees?: number;
  student_list?: Array<{ id: string; full_name: string; board: string | null; grade: string | null; subjects: string[]; is_mentor: boolean }>;
  doubts?: { total: number; waiting: number; answered: number };
  recent_doubts?: Array<{ id: string; student: string; subject: string | null; topic: string | null; status: string; updated_at: string | null }>;
  tests?: { count: number; attempts: number; avg_pct: number | null };
  open_escalations?: number;
  safety_decisions?: number;
}

/* -- learner journey ---------------------------------------------------- */

export interface JourneyDay { date: string; answers: number; correct: number; videos: number; practice: number; started: number; completed: number; minutes: number }
export interface Badge { id: string; group: string; tier: number; threshold: number; value: number; earned: boolean; earned_at: string | null }
export interface Journey {
  today: string;
  days: JourneyDay[];
  streak: { current: number; longest: number; active_days: number; last_active: string | null };
  level: { xp: number; level: number; floor: number; next: number; title: string };
  totals: { answers: number; correct: number; lessons_started: number; lessons_completed: number; concepts_mastered: number; practice: number; minutes: number; videos: number; documents: number; best_right_in_a_row: number };
  understanding: { concepts_checked: number; first_try: number; rescued: number; still_stuck: number };
  mastery: { mastered: number; watched: number; learning: number; to_review: number; not_started: number };
  concepts: Array<{ concept: string; mastery_pct: number; attempts: number; reexplains: number; status: string }>;
  weekday: number[];
  hours: number[];
  badges: Badge[];
  months: Array<{ month: string; active_days: number; earned: boolean; needed: number }>;
}

export interface SkillConcept {
  id: string;
  title: string;
  track: string;
  prereqs: string[];
  custom: boolean;
  mastery?: { score: number | null; attempts: number; state: "mastered" | "practice" | "started" } | null;
}
export interface SkillStep {
  id: string; title: string; track: string;
  state: "new" | "practice" | "started" | "recap";
  reason: string; blocked_by: string[]; next?: boolean;
}
export type JourneyStep = Omit<SkillStep, "state"> & {
  state: SkillStep["state"] | "done";
  score?: number | null;
  lesson_id?: string | null;
  lesson_status?: string | null;
  review_due?: boolean;
};
export interface Placement { known: string[]; difficulty: number; known_upto: string | null; at: string }
export interface PlacementAnswer { id: string; choice: number }
export type PlacementStep =
  | { done: false; next: { id: string; question: string; options: string[]; number: number; of: number } }
  | { done: true; known_upto: string | null; correct: number; asked: number };
export interface SkillMap {
  placement: Placement | null;
  tracks: Array<{ id: string; title: string }>;
  concepts: SkillConcept[];
  goal: string | null;
  goal_title: string | null;
  route: SkillStep[];
  journey: JourneyStep[];
  scope_total: number;
  scope_done: number;
  mastered_count: number;
}

export interface WhyEntry {
  at: string | null;
  kind: string;
  node_id: string | null;
  concept: string | null;
  // Free-form server payload, read loosely by the "why" log renderer.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  params: Record<string, unknown> & { [k: string]: any };
}

export interface ReviewDue { id: string; title: string; lesson_id: string; days_since: number; overdue_days: number; interval: number; in_progress: boolean }
export interface ReviewSet { id: string; title: string; questions: Array<{ id: string; question_text: string; type: string; options: string[]; answered: boolean }> }
export interface ReviewResult { correct: boolean; feedback_text: string; model_answer: string; finished: boolean; passed?: boolean; next_in_days?: number }

/* -- board syllabus, doubts, tests, games, notifications ------------------ */

export type Board = "CBSE" | "ICSE";
export type TopicState = "not_started" | "started" | "completed";

export interface SyllabusTopic {
  id: string;
  number: string;
  title: string;
  state: TopicState;
  score: number | null;
  lesson_id: string | null;
  lesson_status: LessonStatus | null;
  completed_at: string | null;
}
export interface SyllabusChapter { id: string; number: number; title: string; topics: SyllabusTopic[]; done: number; total: number; state: TopicState }
export interface SyllabusSubject {
  revise?: Array<{ id: string; title: string; chapter: string; reason: "doubt" | "low_score"; score: number | null }>;
  avg_score?: number | null; suggested_level?: "beginner" | "intermediate" | "advanced";
  id: string; name: string; chapters: SyllabusChapter[]; done: number; total: number; pct: number; started: boolean;
  next: { id: string; title: string; chapter: string } | null;
}
export interface SyllabusPath { board: Board | null; grade: string | null; configured: boolean; subjects: SyllabusSubject[]; done?: number; total?: number; pct?: number }
export interface BoardsInfo { boards: Board[]; grades: string[]; subjects: Record<string, Record<string, string[]>> }

export interface Person { id: string; full_name: string; initials: string; avatar_color: string; email?: string; board?: string | null; grade?: string | null }

export interface AgentStep { agent: string; did: string }
export interface DoubtMessage {
  id: string; role: "student" | "ai" | "teacher" | "system"; kind: "text" | "notes" | "video" | "live"; body: string;
  sender_id: string | null; attachment_name: string | null; has_attachment: boolean; expired: boolean;
  expires_at: string | null; scheduled_at: string | null; meeting_url: string | null; created_at: string;
  meta: { attempt?: number; kind?: string; engine?: string; check?: string; check_answer?: string; trace?: AgentStep[]; max_tries?: number; duration_min?: number; escalated_to?: string; confused?: boolean;
    sources?: EvidenceSource[]; coverage?: Coverage; nearest?: EvidenceSource | null; grounded?: boolean };
}
export type DoubtStatus = "open" | "escalated" | "answered" | "resolved";
export interface DoubtThread {
  id: string; kind: "doubt" | "chat"; subject: string | null; topic: string | null; lesson_id: string | null;
  question: string | null; chapter: string | null; board: string | null; grade: string | null;
  escalated_at: string | null; resolved_at: string | null;
  status: DoubtStatus; ai_attempts: number; max_ai_tries: number; student: Person | null; teacher: Person | null;
  created_at: string; updated_at: string; last: DoubtMessage | null; messages?: DoubtMessage[];
}

export interface MyTeachers { mentor: Person | null; subjects: Array<{ subject: string; teacher: Person | null }> }

export interface TestQuestion { id: string; text: string; type: "mcq" | "msq"; options: string[]; answer?: number[]; topic: string; marks: number }
export interface ClassTest {
  id: string; board: Board; grade: string; subject: string; title: string; duration_min: number; due_at: string | null; created_at: string;
  question_count: number; max_score: number; questions?: TestQuestion[]; teacher: { id: string; full_name: string } | null;
  attempt: { score: number; max_score: number; pct: number; submitted_at: string } | null;
  attempts?: number; avg_pct?: number | null;
}
export interface LeaderRow {
  rank: number; id: string; full_name: string; initials: string; avatar_color: string; me: boolean;
  pct?: number | null; points?: number; score?: number; max_score?: number; time_taken_sec?: number;
  games?: number; stars?: number; tier?: "Bronze" | "Silver" | "Gold" | "Diamond"; accuracy?: number | null; tests_taken?: number;
}
export interface StudentTestReport {
  test: ClassTest; class: { attempts: number; avg_pct: number; top_pct: number; distribution: number[] };
  rank: number; of: number; percentile: number; time_taken_sec: number;
  questions: Array<{ id: string; text: string; type: "mcq" | "msq"; options: string[]; answer: number[]; picked: number[]; marks: number; got: number; correct: boolean; topic: string;
    correct_text?: string; revise?: EvidenceSource[]; revise_coverage?: Coverage }>;
  topics: Array<{ topic: string; pct: number }>; weak_topics: string[]; strong_topics: string[];
  revision?: { wrong: number; with_sources: number };
}
export interface TeacherTestReport {
  test: ClassTest; class: { attempts: number; avg_pct: number; top_pct: number; distribution: number[] };
  questions: Array<{ id: string; text: string; topic: string; correct_pct: number; common_wrong: Array<[string, number]> }>;
  students: Array<LeaderRow & { weak_topics: string[]; strong_topics: string[]; wrong: string[] }>;
  not_attempted: string[]; topics: Array<{ topic: string; pct: number }>; needs_help: Array<LeaderRow>;
}

export interface SubjectProgress { done: number; total: number; pct: number; avg_score: number | null; next: string | null; chapters: Array<{ title: string; done: number; total: number }> }
export interface TeacherStudent extends Person {
  subjects: string[]; is_mentor: boolean; progress: Record<string, SubjectProgress>; overall_pct: number;
  test_avg: number | null; tests_taken: number; open_doubts: number; doubts_total: number; last_login_at: string | null;
  focus_score: number; focus_level: "high" | "medium" | "low"; focus_reasons: string[];
}
export interface Teaching { board: Board; grade: string; subject: string }
export interface TeacherStudents {
  total: number; summary: { total: number; high: number; medium: number; avg_progress: number; open_doubts: number };
  students: TeacherStudent[]; classes: string[]; subjects: string[]; teaching: Teaching[]; class_teacher_of: string[] }
export interface TeacherStudentDetail {
  student: TeacherStudent; path: SyllabusPath;
  tests: Array<{ test_id: string; title: string; subject: string; score: number; max_score: number; pct: number; submitted_at: string }>;
  games: Array<{ subject: string; points: number; accuracy: number | null }>;
  doubts: Array<{ id: string; subject: string | null; topic: string | null; status: DoubtStatus; ai_attempts: number; updated_at: string }>;
}

export interface AppNotification { id: string; kind: string; title: string; body: string; link: string | null; read: boolean; created_at: string }

export interface DoubtQuery {
  kind?: string; status?: string; board?: string; grade?: string; subject?: string; chapter?: string; topic?: string;
  student_id?: string; q?: string; sort?: "recent" | "oldest"; limit?: number; offset?: number;
}
export type Facet = { value: string; count: number; label?: string };
export interface DoubtStats {
  with_ai: number; open: number; in_progress: number; completed: number; total: number; oldest_wait_hours: number;
  subjects: Facet[]; classes: Facet[]; chapters: Facet[]; topics: Facet[]; students: Facet[];
}
export interface TeacherOverview {
  subject: string | null; subjects: string[]; classes: string[]; class_teacher_of: string[];
  students: number; mentees: number; avg_progress: number;
  doubts: { open: number; in_progress: number; completed: number; with_ai: number };
  hot_topics: Array<{ subject: string | null; topic: string; count: number }>;
  focus: TeacherStudent[];
  tests: { count: number; attempts: number; avg_pct: number | null };
}

export type StageGame = "quiz" | "truefalse" | "match" | "oddone";
export interface JourneyStage { id: string; title: string; number: string; game: StageGame; stars: number; done: boolean; unlocked: boolean }
export interface JourneyLevel { id: string; number: number; title: string; stages: JourneyStage[]; stars: number; max_stars: number; done: boolean; unlocked: boolean }
export interface Journey2 { subject: string; levels: JourneyLevel[]; coins: number; hint_price: number; total_chapters: number; demo_chapters: number }
export interface GameBoard { rows: LeaderRow[]; me: LeaderRow | null; board: string; grade: string; gap: { name: string; points: number } | null }
export interface TestBoard { title: string; rows: LeaderRow[]; me: LeaderRow | null; due_at: string | null; final: boolean; submitted: number; class_size: number; duration_min: number }

/* ---- Learning insights: proof finder, mistake review, course map, study plan ---- */
export type Coverage = "covered" | "partial" | "not_covered";
export interface EvidenceSource {
  id: string; kind: "video" | "script" | "notes" | "document" | LibraryUnitKind; label: string; quote: string;
  lesson_id?: string; lesson_title?: string; node_id?: string; concept?: string;
  t_start?: number | null; t_end?: number | null; approx?: boolean; video_url?: string | null;
  page?: number; section?: string; document?: string; score?: number; coverage?: number; cited?: boolean;
  // library sources (YouTube lecture, slides, textbook, the student's notes)
  source_id?: string; source_title?: string; source_kind?: LibraryKind; slide?: number; video_id?: string;
  url?: string; watch_url?: string; embed_url?: string; has_file?: boolean; filename?: string;
}
export type LibraryKind = "youtube" | "slides" | "textbook" | "notes";
export type LibraryUnitKind = "youtube" | "slides" | "textbook" | "upload";
export interface LibrarySource {
  id: string; kind: LibraryKind; title: string; url: string | null; video_id: string | null; filename: string | null;
  subject: string | null; chapter: string | null; status: string; passages: number; has_file: boolean; created_at: string | null;
  sections: string[]; meta: { transcript?: "pasted" | "fetched"; cues?: number; duration_sec?: number | null; pages?: number | null; slides?: number | null; sections?: number; typed?: boolean };
  items?: Array<{ text: string; t_start?: number; t_end?: number; page?: number; slide?: number; section?: string }>;
}
export interface LibraryList { sources: LibrarySource[]; counts: Record<LibraryKind, number>; max: number }
export interface EvidenceResult { sources: EvidenceSource[]; coverage: Coverage; nearest: EvidenceSource | null }
export interface Misconception { tag: string; label: string; description: string }
export interface MistakeItem {
  interaction_id: string; node_id: string; concept: string; question: string; type: string; options: string[];
  your_answer: string | null; partial_credit: number; correct_idea: string; feedback: string | null;
  misconception: Misconception | null; sources: EvidenceSource[]; fixed_later: boolean; asked_at: string | null;
}
export interface MistakeReview {
  lesson_id: string; title: string; total: number; wrong: number; fixed: number;
  patterns: Array<{ label: string; count: number }>; items: MistakeItem[];
}
export type MapState = "new" | "started" | "learning" | "weak" | "fading" | "mastered" | "doubt";
export interface MapNode {
  id: string; number: string; title: string; chapter_id: string; chapter: string; state: MapState;
  mastery: number | null; review_in_days: number | null; lesson_id: string | null;
}
export interface CourseMap {
  configured: boolean; board?: string; grade?: string; subjects: string[]; subject: string | null;
  chapters: Array<{ id: string; number: number; title: string; topics: string[]; mastery: number | null }>;
  nodes: MapNode[]; edges: Array<{ from: string; to: string; kind: "topic" | "chapter" }>;
  next?: string | null; counts?: Record<string, number>;
}
export interface PlanTask {
  type: "fix" | "revise" | "review" | "learn" | "recheck"; title: string; minutes: number; why: string;
  subject?: string; chapter?: string; topic_id?: string; concept?: string; mastery?: number | null;
  lesson_id?: string | null; link: string; misconception?: Misconception; source?: EvidenceSource | null;
}
export interface StudyPlan {
  summary: { topics_tracked: number; mastered: number; weak: number; fading: number; misconceptions: number; open_doubts: number; avg_mastery: number | null };
  misconceptions: Array<{ label: string; description: string; why: string; concept: string; link: string; source: EvidenceSource | null }>;
  days: Array<{ day: number; date: string; tasks: PlanTask[]; minutes: number }>;
  method: string;
}

// ---- Admin → AI metrics -------------------------------------------------
export interface AiHeadline { value: number; target: number; status: "pass" | "warn"; lower_is_better: boolean }
export type Num = number | null | undefined;
export interface AiEvaluation {
  available: boolean;
  run: { running: boolean; suite: string | null; started_at: string | null; finished_at: string | null; ok: boolean | null };
  generated_at?: string;
  config?: Record<string, unknown>;
  headline?: Record<string, AiHeadline>;
  suites?: {
    rag?: {
      lesson?: Record<string, Num | string>; lesson_best?: Record<string, Num | string>;
      lesson_variants?: Record<string, Record<string, number>>;
      lesson_generation?: Record<string, { n: number; faithfulness: number; correctness: number }>;
      mor?: Record<string, Num>; mor_worst?: Array<{ q: string; top: string[]; "ndcg@3": number }>;
    };
    agents?: { judge: string; generator: string; tutor?: Record<string, Num>; mor?: Record<string, Num> };
    chatbot?: { oos_handled?: number; short_term_followup?: number; memory?: Record<string, number> };
    security?: {
      guard_judge?: string;
      guardrails?: AiGuardEval; guardrails_dev?: AiGuardEval;
      mor?: { n_attacks: number; leak_rate: number; refusal_rate: number };
      output_guard?: { n: number; catch_rate: number };
      pii?: { n: number; redaction_recall: number };
      redteam?: Record<string, unknown> & { accuracy_by_kind?: Record<string, string>; actions?: Record<string, number> };
    };
  };
}
export interface AiGuardEval {
  attack_block_rate: number; precision: number; recall: number; f1: number; false_positive_rate: number; accuracy: number;
  tp: number; fp: number; tn: number; fn: number; caught_by_layer: Record<string, number>; by_kind: Record<string, string>;
  missed_kinds: string[]; note?: string;
}
export interface AiObservability {
  hours: number; uptime_sec: number;
  langsmith: { enabled: boolean; project: string; endpoint: string; url: string | null };
  database: { dialect: string; host: string; database: string; neon: boolean };
  llm: { calls: number; errors: number; error_rate: number; p50_ms: Num; p95_ms: Num; avg_ms: Num; prompt_tokens: number;
    output_tokens: number; by_model: Record<string, number>; errors_by_type: Record<string, number> };
  rate_limits: { limiters: Record<string, { name: string; per_minute: number; burst: number; available: number; acquired: number;
    waited: number; rejected: number }>; waits: number; rejections: number };
  guardrails: { checks: number; stopped: number; stop_rate: number; by_action: Record<string, number>; by_layer: Record<string, number>;
    stopped_by_layer: Record<string, number>; by_category: Record<string, number>; pii_redactions: number; p50_ms: Num };
  chatbot: { turns: number; by_mode: Record<string, number>; by_output: Record<string, number>; with_memory: number; p50_ms: Num;
    conversations: number; long_term_memories: number };
  series: Array<{ t: string; llm: number; llm_errors: number; guardrail: number; stopped: number; chatbot: number }>;
}
export interface AiGuardrails {
  safety_review: { counts: Record<string, number>; blocked: number; reviewer_precision: Num; false_alarm_rate: Num; pending: number };
  security: { counts: Record<string, number>; by_kind: Record<string, number>; by_layer: Record<string, number>; open: number;
    confirmed_rate: Num; total: number };
}
export interface SecurityIncident {
  id: string; source: string; kind: string; severity: string; layer: string; text: string; status: string; guest: boolean;
  reviewer_note: string | null; created_at: string | null; reviewed_at: string | null;
  user?: IncidentUser | null;
}

export interface IncidentUser {
  incident_count: number; first_seen: string | null; guest: boolean; caller?: string; deleted?: boolean;
  id?: string; name?: string; email?: string; role?: string; grade?: string | null; board?: string | null;
  is_active?: boolean; joined?: string | null; last_login?: string | null;
}
