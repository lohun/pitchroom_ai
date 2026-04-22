const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface FetchOptions extends RequestInit {
  skipAuth?: boolean;
}

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function fetchApi<T>(
  endpoint: string,
  options: FetchOptions = {}
): Promise<T> {
  const { skipAuth = false, ...fetchOptions } = options;

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...fetchOptions.headers,
  };

  if (!skipAuth) {
    const token = getToken();
    if (token) {
      (headers as Record<string, string>)["Authorization"] = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_URL}${endpoint}`, {
    ...fetchOptions,
    headers,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "An error occurred" }));
    throw new ApiError(response.status, error.detail);
  }

  return response.json();
}

function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("token");
}

export async function login(email: string, password: string) {
  return fetchApi<{ access_token: string; token_type: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
    skipAuth: true,
  });
}

export async function register(email: string, password: string) {
  return fetchApi<{ access_token: string; token_type: string }>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
    skipAuth: true,
  });
}

export interface Session {
  id: string;
  user_id: string;
  duration_minutes: number;
  pitch_type: string;
  status: "pending" | "active" | "completed";
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  feedback?: SessionFeedback;
}

export interface SessionFeedback {
  id: string;
  session_id: string;
  overall_score: number;
  strengths: string[];
  weaknesses: string[];
  detailed_feedback: string;
  created_at: string;
}

export interface CreateSessionResponse {
  session_id: string;
  message: string;
}

export async function getSessions(): Promise<Session[]> {
  return fetchApi<Session[]>("/sessions");
}

export async function getSession(id: string): Promise<Session> {
  return fetchApi<Session>(`/sessions/${id}`);
}

export interface CreateSessionPayload {
  duration_limit_minutes: number;
  pitch_type: string;
}

export async function createSession(payload: CreateSessionPayload): Promise<CreateSessionResponse> {
  return fetchApi<CreateSessionResponse>("/sessions", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getSessionFeedback(id: string): Promise<SessionFeedback> {
  return fetchApi<SessionFeedback>(`/sessions/${id}/feedback`);
}

export async function updateSessionStatus(
  id: string,
  status: "active" | "completed"
): Promise<Session> {
  if (status == "active") {
    return fetchApi<Session>(`/sessions/${id}/start`, {
      method: "POST",
      body: JSON.stringify({ status }),
    });
  }
  return fetchApi<Session>(`/sessions/${id}/end`, {
    method: "POST",
    body: JSON.stringify({ status }),
  });
}

export { getToken, fetchApi, ApiError };