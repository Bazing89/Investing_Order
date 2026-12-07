export interface AssessmentScope {
  employee_id?: number;
  persona_id?: number;
  role: string;
  focus: string;
  topics: string[];
}

export interface CoverageResult {
  signals?: Record<"experience" | "reasoning" | "outcomes", { status: "missing" | "partial" | "supported"; explanation: string }> | null;
  readiness?: "enough" | "more_information" | "unable_to_assess";
  readiness_reason?: string;
  mode?: "ai";
  overall: "needs_information" | "starting_point" | "well_covered";
  preliminary: boolean;
  incomplete: boolean;
  assessed_at: string;
  topics: {
    topic: string;
    status: "missing" | "partial" | "well_supported";
    dimensions: string[];
    evidence: {
      section_id: number;
      document_id: number;
      filename: string;
      heading: string;
      page: number | null;
      quote: string;
      source_kind: "document" | "interview";
    }[];
  }[];
  suggestions: { topic: string; gap: string; document_type: string; information: string }[];
}

export interface CoverageState {
  state: "not_checked" | "queued" | "running" | "current" | "failed";
  scope_label: string;
  eligible: number;
  pending: number;
  failed: number;
  unavailable: number;
  result: CoverageResult | null;
  analyzed: number;
  message: string | null;
}
