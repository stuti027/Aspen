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

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function requestJson<TResponse>(
  path: string,
  init: RequestInit,
): Promise<TResponse> {
  let response: Response;
  try {
    const headers = new Headers(init.headers);
    const token = localStorage.getItem("access_token");
    if (token) headers.set("Authorization", `Bearer ${token}`);
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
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
    throw new ApiError(message, response.status);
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
    if (!localStorage.getItem("access_token")) {
      throw new ApiError("Authentication is required.", 401);
    }
    return requestJson<UserProfile>("/api/auth/me", {});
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
