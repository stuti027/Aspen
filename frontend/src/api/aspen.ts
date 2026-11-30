import type {
  AuthRequest,
  AuthToken,
  CustomTestRequest,
  OrchestrationResponse,
  OrchestrationTestRequest,
  TestResponse,
  UIUXTestRequest,
  UserProfile,
} from "../types/aspen";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.DEV ? "http://127.0.0.1:8000" : window.location.origin);

async function requestJson<TResponse>(
  path: string,
  init: RequestInit,
): Promise<TResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch {
    throw new Error("Cannot reach Aspen API. Check that the backend is running at http://127.0.0.1:8000.");
  }

  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string") message = payload.detail;
      else if (payload.detail) message = JSON.stringify(payload.detail);
    } catch {
      // Keep the HTTP status message when the server does not return JSON.
    }
    throw new Error(message);
  }

  return (await response.json()) as TResponse;
}

async function postJson<TResponse>(
  path: string,
  body: unknown,
): Promise<TResponse> {
  return requestJson<TResponse>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const aspenApi = {
  register: (payload: AuthRequest) =>
    postJson<{ id: number; email: string }>("/api/auth/register", payload),
  login: (payload: AuthRequest) =>
    postJson<AuthToken>("/api/auth/login", payload),
  currentUser: async () => {
    const token = localStorage.getItem("access_token");
    if (!token) throw new Error("Sign in to load your account details.");
    return requestJson<UserProfile>("/api/auth/me", {
      headers: { Authorization: `Bearer ${token}` },
    });
  },
  requestPasswordReset: (payload: { email: string }) =>
    postJson<{ message: string }>("/api/auth/forgot-password", payload),
  resetPassword: (payload: { token: string; password: string }) =>
    postJson<{ message: string }>("/api/auth/reset-password", payload),
  runCustomTest: (payload: CustomTestRequest) =>
    postJson<TestResponse>("/api/tests/run-custom-test", payload),
  runUIUXTest: (payload: UIUXTestRequest) =>
    postJson<TestResponse>("/api/tests/run-uiux-test", payload),
  runOrchestrationTest: (payload: OrchestrationTestRequest) =>
    postJson<OrchestrationResponse>("/api/tests/run-orchestration-test", payload),
};
