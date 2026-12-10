export type StepAction = "navigate" | "click" | "fill" | "screenshot";

export interface TestStep {
  action: StepAction;
  params: Record<string, string>;
}

export interface CustomTestRequest {
  url: string;
  steps: TestStep[];
  enable_time_simulation: boolean;
  time_jump_ms: number;
}

export interface UIUXTestRequest {
  url: string;
}

export type TestAgent = "functionality" | "time_simulation" | "uiux";

export interface OrchestrationTestRequest {
  url: string;
  selected_agents: TestAgent[];
  functionality_steps: TestStep[];
  time_jump_ms: number;
  max_retries: number;
}

export interface AuthRequest {
  email: string;
  password: string;
  username?: string;
}

export interface UserProfile {
  id: number;
  username: string | null;
  email: string;
  created_at: string;
}

export interface AuthToken {
  access_token: string;
  token_type: string;
}

export interface ActionResult {
  status?: string;
  action?: string;
  agent?: string;
  error?: string;
  step_index?: number;
  message?: string;
  result?: unknown;
  simulated_timestamp?: string;
  [key: string]: unknown;
}

export interface UXFinding {
  title?: string;
  category?: string;
  severity?: "critical" | "high" | "medium" | "low" | string;
  description?: string;
  evidence?: string;
  recommendation?: string;
  affected_url?: string;
  viewport?: string;
  viewports?: string[];
  screenshot?: string;
  selector?: string;
}

export interface ViewportEvidence {
  name: string;
  width: number;
  height: number;
  screenshot?: string;
  finding_count?: number;
  finding_occurrences?: number;
}

export interface UIUXResult {
  agent?: string;
  url?: string;
  page_title?: string;
  summary?: {
    viewport_count?: number;
    total_findings?: number;
    severity_counts?: Record<string, number>;
    [key: string]: unknown;
  };
  viewports?: ViewportEvidence[];
  findings?: UXFinding[];
  llm_evaluation?: {
    overall_summary?: string;
    strengths?: string[];
    findings?: UXFinding[];
    [key: string]: unknown;
  };
  [key: string]: unknown;
}

export interface TestResponse {
  status?: string;
  url?: string;
  simulated_timestamp?: string | null;
  results?: ActionResult[];
  screenshot?: string;
  agent?: string;
  viewports?: ViewportEvidence[];
  findings?: UXFinding[];
  llm_evaluation?: UIUXResult["llm_evaluation"];
  summary?: UIUXResult["summary"];
  [key: string]: unknown;
}

export interface OrchestrationResponse {
  status?: string;
  agent?: string;
  test_plan?: Record<string, unknown>;
  execution_results?: {
    status?: string;
    results?: Array<{
      agent?: string;
      status?: string;
      error?: string;
      attempts?: number;
      result?: unknown;
    }>;
    shared_context?: {
      completed_results?: Record<string, unknown>;
    };
    [key: string]: unknown;
  };
  [key: string]: unknown;
}

export type RunKind = "custom" | "uiux" | "orchestration";

export interface SavedTestRun {
  id: string;
  kind: RunKind;
  url: string;
  createdAt: string;
  status: string;
  response: TestResponse | OrchestrationResponse;
}

export interface SavedTarget {
  id: string;
  name: string;
  url: string;
  preset: {
    kind: RunKind;
    steps: TestStep[];
    selectedAgents: TestAgent[];
    enableTimeSimulation: boolean;
    timeJumpMs: number;
    maxRetries: number;
  };
}
