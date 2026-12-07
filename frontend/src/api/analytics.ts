import { requestJson } from "./client";

/** One person or a team, for the icon by a persona's name. Null for all documents and for a persona the viewer can't see (its name is hidden too). */
export type PersonaKind = "individual" | "team" | null;

/** Response of GET /api/analytics/chat/summary (see backend/app/services/ChatStorage/analytics/metrics.py). */

/** How one user used one persona picked in chat. */
export interface PersonaUserUsage {
  persona_id: number;
  persona: string;
  persona_kind: PersonaKind;
  user_id: string;
  // The user's name, or their email when they never set one.
  user: string;
  // Chats where this persona was picked.
  conversations: number;
  // Every message (questions and replies) with this persona, across those chats.
  messages: number;
  // Finished questions (stopped replies left out), the base of answered_rate.
  requests: number;
  answered: number;
  answered_rate: number | null;
  // Replies that failed with an error, out of the same questions.
  errors: number;
  usage_ms: number;
  last_used: string;
}

/** How deep chats go in the range: one question or a back and forth, and how long they ran. */
export interface ConversationDepth {
  // Chats with at least one question in the range.
  conversations: number;
  single_turn: number;
  multi_turn: number;
  avg_questions: number | null;
  // By estimated time in chat: under 1 minute, 1 to 10 minutes (both edges), over 10 minutes.
  short: number;
  medium: number;
  long: number;
}

/** A question people type often. Wordings that differ only in case, punctuation or spacing count together; suggested starter questions are left out. */
export interface CommonQuestion {
  // The latest wording someone used.
  question: string;
  asks: number;
  conversations: number;
  // Who it was asked of, most asks first. persona_id is null for chats with no persona picked.
  personas: { persona_id: number | null; persona: string; persona_kind: PersonaKind; asks: number }[];
  last_asked: string;
}

/** Interview answers given in the range (see ChatStorage/analytics/interviews.py). */
export interface InterviewPatterns {
  interviews: number;
  answers: number;
  // Mean words per answer, null when there were no answers.
  avg_answer_words: number | null;
  // Topics answered in interviews the AI interviewer ran, and how many of those took at least one follow-up question.
  topics_covered: number;
  topics_followed_up: number;
  follow_up_rate: number | null;
  topics: { topic: string; interviews: number; answers: number }[];
}

/** How every finished reply ended. requests = answered + no_answer + error; cancelled (the asker left) is not a request. */
export interface AnswerOutcomes {
  answered: number;
  no_answer: number;
  error: number;
  cancelled: number;
}

/** The same headline numbers for the equally long period just before the range, for each tile's change. */
export interface PeriodTotals {
  from: string;
  to: string;
  conversations: number;
  requests: number;
  answered: number;
  answered_rate: number | null;
  usage_ms: number;
  used_personas: number;
  active_users: number;
}

/** One UTC day of the activity chart; every day in the range is present, zeros included. */
export interface DailyActivity {
  day: string;
  conversations: number;
  questions: number;
  answered: number;
  // Questions whose reply was a no-answer or an error.
  unanswered: number;
}

/** A question whose reply was "no answer", grouped like common questions. */
export interface UnansweredQuestion {
  question: string;
  asks: number;
  persona_id: number | null;
  persona: string;
  persona_kind: PersonaKind;
  last_asked: string;
}

/** Something the AI interviewer flagged as still missing from a topic. */
export interface InterviewGap {
  interview_id: string;
  // Whose interview it was (the subject's name, or "Interview").
  subject: string;
  topic: string;
  gap: string;
}

export interface KnowledgeGaps {
  unanswered_total: number;
  // Top unanswered questions, most asked first.
  unanswered: UnansweredQuestion[];
  interview_gaps_total: number;
  // A sample of the most recent flagged gaps.
  interview_gaps: InterviewGap[];
}

export interface CitedDocument {
  document_id: number;
  title: string;
  // Replies that cited it at least once.
  answers: number;
  last_cited: string;
}

export interface UncitedDocument {
  document_id: number;
  title: string;
  persona_id: number;
  persona: string;
  persona_kind: PersonaKind;
}

/** Only documents the viewer can open are named. */
export interface DocumentCitations {
  answers_with_citations: number;
  // Most cited first.
  cited: CitedDocument[];
  // Source documents of published personas in scope, and how many were cited in the range.
  sources: number;
  sources_cited: number;
  never_cited: UncitedDocument[];
}

/** Pilot success measures, each from stored data; null when there's nothing to measure yet. */
export interface PilotMeasures {
  interviews_measured: number;
  avg_interview_minutes: number | null;
  drafts_measured: number;
  median_hours_to_draft: number | null;
  topics_summarized: number;
  topics_fully_captured: number;
  published_personas: number;
  working_personas: number;
}

export interface WeeklyUsers {
  // Monday of the week (UTC), YYYY-MM-DD.
  week_start: string;
  users: number;
}

/** Admins only; null for everyone else. */
export interface Adoption {
  active_users: number;
  // Also chatted in the previous period.
  returning_users: number;
  // First chat ever was in this range.
  new_users: number;
  weekly: WeeklyUsers[];
}

/** Each persona counted once by its latest version. Admins see all; others the personas they own or contribute to. */
export interface ReviewFunnel {
  draft: number;
  in_review: number;
  approved: number;
  rejected: number;
  published: number;
  avg_review_hours: number | null;
  reviews_measured: number;
}

/** How long answered replies took (question to end of reply). No-answer replies skip the model, so they're left out. */
export interface ResponseTimes {
  replies_measured: number;
  median_ms: number | null;
  p95_ms: number | null;
}

/** Answers from personas built with someone who has since left the company: the knowledge the platform kept. */
export interface RetainedKnowledge {
  answers: number;
  personas: number;
  // Up to three of the departed contributors' names.
  people: string[];
}

export interface ChatAnalytics {
  from: string;
  to: string;
  // "all" for admins, "own" for everyone else
  scope: "all" | "own";
  conversations: number;
  // Finished questions; stopped replies are left out.
  requests: number;
  answered: number;
  answered_rate: number | null;
  // Total time spent in chat over the range: replies plus short gaps between questions.
  usage_ms: number;
  // Distinct personas picked in chat.
  used_personas: number;
  persona_users: PersonaUserUsage[];
  // Document-based persona totals retained for existing API clients.
  personas: { employee_id: number; name: string; conversations: number }[];
  topics: { topic: string; conversations: number; questions: number }[];
  // Top five, most asked first.
  questions: CommonQuestion[];
  interviews: InterviewPatterns;
  // People who sent at least one question in the range (just you for "own").
  active_users: number;
  outcomes: AnswerOutcomes;
  previous: PeriodTotals;
  daily: DailyActivity[];
  gaps: KnowledgeGaps;
  citations: DocumentCitations;
  pilot: PilotMeasures;
  adoption: Adoption | null;
  review: ReviewFunnel;
  response_times: ResponseTimes;
  retained: RetainedKnowledge;
  depth: ConversationDepth;
}

/** The days analytics covers: the last `days` days up to today, or two picked UTC dates (both included, YYYY-MM-DD). */
export type AnalyticsRange = { days: number } | { start: string; end: string };

/** The query string both analytics endpoints take for a range. */
export const rangeQuery = (range: AnalyticsRange) => "days" in range ? `days=${range.days}` : `start=${range.start}&end=${range.end}`;

export function getChatAnalytics(token: string, range: AnalyticsRange): Promise<ChatAnalytics> {
  return requestJson<ChatAnalytics>(`/api/analytics/chat/summary?${rangeQuery(range)}`, { token });
}
