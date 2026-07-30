// Event shapes emitted by the backend WebSocket. Loose by design — the reducer
// reads only the fields it needs.
export type WsEvent = {
  type: string;
  agent?: string;
  iteration?: number;
  message?: string;
  text?: string;
  ai_score?: number;
  meaning_score?: number;
  best_score?: number;
  original_score?: number;
  stop_reason?: string;
  iterations?: number;
  accepted?: boolean;
  reason?: string;
  plan?: EditPlan;
  report?: any;
  stat?: StatReport;
  forensic?: ForensicReport;
  style?: any;
  [k: string]: any;
};

export interface SignalScore {
  name: string;
  score: number;
  weight: number;
  evidence: string;
  detail?: Record<string, any>;
}

export interface StatReport {
  composite: number;
  signals: SignalScore[];
  confidence: number;
  sentence_lengths: number[];
  num_words: number;
  num_sentences: number;
}

export interface ForensicEvidence {
  evidence: string;
  severity: number;
  exact_sentence?: string;
  missing_human_trait?: string;
}

export interface ForensicReport {
  ai_likelihood: number;
  confidence?: number;
  evidence: ForensicEvidence[];
}

export interface EditPlanIssue {
  signal: string;
  instruction: string;
  examples?: string[];
}
export interface EditPlan {
  issues: EditPlanIssue[];
  global_guidance?: string;
  preserve?: string;
}

export type AgentName =
  | "ingest" | "planner" | "humanizer" | "statistical"
  | "forensic" | "meaning" | "style" | "system";

export interface TimelineMessage {
  id: number;
  agent: AgentName;
  iteration: number;
  kind: string;
  text: string;
  data?: any;
}

export interface IterationRecord {
  n: number;
  plan?: EditPlan;
  fromText: string;          // text this pass started from (diff base)
  text: string;              // resulting text (live-updates while streaming)
  reasoning: string;
  streaming: boolean;
  stat?: StatReport;
  forensic?: ForensicReport;
  meaning?: any;
  aiScore?: number;
  meaningScore?: number;
  bestScore?: number;
  accepted?: boolean;
  reason?: string;
}

export interface ScorePoint {
  iteration: number;
  ai: number;
  best: number;
  meaning: number;
  accepted: boolean;
}

export type RunStatus = "idle" | "running" | "done" | "error";

export interface SessionState {
  seq: number;               // monotonic id source for timeline keys
  status: RunStatus;
  errorMessage?: string;
  originalText: string;
  originalScore?: number;
  bestText: string;
  bestScore?: number;
  currentIteration: number;
  iterations: IterationRecord[];
  timeline: TimelineMessage[];
  scoreHistory: ScorePoint[];
  signals: SignalScore[];         // latest statistical signals (for bars)
  forensic?: ForensicReport;      // latest prosecutor verdict
  meaningScore?: number;
  final?: {
    best_text: string;
    best_score: number;
    original_score: number;
    iterations: number;
    stop_reason: string;
  };
}
