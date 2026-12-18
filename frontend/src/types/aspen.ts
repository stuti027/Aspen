export type StepAction =
  | "navigate"
  | "click"
  | "fill"
  | "screenshot"
  | "assert_text"
  | "assert_url"
  | "wait";
export type WorkflowMode = "automated" | "custom";

export interface TestStep {
  action: StepAction;
  params: Record<string, string>;
}

export interface CustomTestRequest {
  url: string;
  workflow_mode?: WorkflowMode;
  custom_steps?: TestStep[];
  steps?: TestStep[];
  enable_time_simulation: boolean;
  time_jump_ms: number;
  auth_mode?: AuthMode;
  test_email?: string;
  test_password?: string;
  test_username?: string;
  login_url?: string;
  signup_url?: string;
  max_actions?: number;
}

export interface UIUXTestRequest {
  url: string;
}

export type TestAgent = "functionality" | "time_simulation" | "uiux";

export interface OrchestrationTestRequest {
  url: string;
  selected_agents: TestAgent[];
  functionality_steps: TestStep[];
  functionality_config?: FunctionalityTestConfig;
  time_jump_ms: number;
  max_retries: number;
}

export type AuthMode = "none" | "login" | "register_and_login";

export interface FunctionalityTestConfig {
  workflow_mode?: WorkflowMode;
  custom_steps?: TestStep[];
  auth_mode?: AuthMode;
  test_email?: string;
  test_password?: string;
  test_username?: string;
  login_url?: string;
  signup_url?: string;
  max_actions?: number;
}

export interface FunctionalityCheck {
  name: string;
  action_type: string;
  target: string;
  status: "passed" | "failed" | "skipped" | string;
  duration_ms: number;
  url_before: string;
  url_after: string;
  errors: string[];
  reason?: string;
  screenshot?: string | null;
  screenshots?: string[];
}

export interface FunctionalitySummary {
  total_checks: number;
  passed: number;
  failed: number;
  skipped: number;
  console_error_count: number;
  network_error_count: number;
  auth_status: string;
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
  agent?: string;
  workflow_mode?: WorkflowMode;
  url?: string;
  page_title?: string;
  simulated_timestamp?: string | null;
  results?: ActionResult[];
  screenshot?: string;
  screenshots?: string[];
  steps?: FunctionalityCheck[];
  checks?: FunctionalityCheck[];
  summary?: FunctionalitySummary | UIUXResult["summary"];
  viewports?: ViewportEvidence[];
  findings?: UXFinding[];
  llm_evaluation?: UIUXResult["llm_evaluation"];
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
    workflowMode?: WorkflowMode;
    selectedAgents: TestAgent[];
    timeJumpMs: number;
    maxRetries: number;
  };
}
