export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type TargetLevel = "junior" | "middle" | "senior";

export interface HealthStatus {
  status: string;
  postgres: string;
  pgvector: string;
  redis: string;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  target_level: TargetLevel;
  preferences: Record<string, unknown>;
  created_at: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
  target_level: TargetLevel;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface Category {
  id: number;
  slug: string;
  name: string;
  description: string;
  materials_count: number;
  tests_count: number;
}

export interface MaterialSummary {
  id: number;
  category_id: number;
  category_slug: string;
  category_name: string;
  level: TargetLevel;
  title: string;
  summary: string;
  reading_time_minutes: number;
  is_ai_generated: boolean;
  created_at: string;
}

export interface MaterialDetail extends MaterialSummary {
  content_md: string;
}

export interface ChatSource {
  material_id: number;
  title: string;
  category_slug: string;
  category_name: string;
  level: TargetLevel;
  excerpt: string;
  similarity: number;
}

export interface ChatMessage {
  id: number;
  session_id: number;
  role: "user" | "assistant";
  content: string;
  sources: ChatSource[];
  created_at: string;
}

export interface ChatSession {
  id: number;
  title: string;
  created_at: string;
}

export interface ChatSessionDetail extends ChatSession {
  messages: ChatMessage[];
}

export interface ChatTurn {
  session_id: number;
  session_title: string;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

export interface QuestionPublic {
  id: number;
  order_num: number;
  question_text: string;
  options: string[];
}

export interface TestSummary {
  id: number;
  category_id: number;
  category_slug: string;
  category_name: string;
  level: TargetLevel;
  title: string;
  questions_count: number;
  is_ai_generated: boolean;
  created_at: string;
}

export interface TestDetail extends TestSummary {
  questions: QuestionPublic[];
}

export interface AttemptAnswer {
  id: number;
  attempt_id: number;
  question_id: number;
  order_num: number;
  question_text: string;
  options: string[];
  selected_index: number;
  correct_index: number;
  is_correct: boolean;
  base_explanation: string;
  ai_explanation: string | null;
  answered_at: string;
}

export interface TestAttemptSummary {
  id: number;
  test_id: number;
  test_title: string;
  category_slug: string;
  category_name: string;
  level: TargetLevel;
  score: number;
  total_questions: number;
  answered_count: number;
  started_at: string;
  completed_at: string | null;
}

export interface TestAttemptDetail extends TestAttemptSummary {
  answers: AttemptAnswer[];
}

export interface SubmitAnswerResult {
  answer: AttemptAnswer;
  score: number;
  total_questions: number;
  answered_count: number;
  is_completed: boolean;
  completed_at: string | null;
  explanation_cached: boolean;
}

function extractErrorMessage(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object" || !("detail" in body)) {
    return fallback;
  }
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item === "object" && "msg" in item
          ? String((item as { msg: unknown }).msg)
          : ""
      )
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join("; ");
    }
  }
  return fallback;
}

async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    cache: "no-store",
    credentials: "include",
  });

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    throw new Error(extractErrorMessage(body, `Помилка запиту (${response.status})`));
  }

  return response.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthStatus> {
  return apiRequest<HealthStatus>("/api/health");
}

export async function registerUser(payload: RegisterPayload): Promise<User> {
  return apiRequest<User>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function loginUser(payload: LoginPayload): Promise<User> {
  return apiRequest<User>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logoutUser(): Promise<void> {
  await apiRequest<{ status: string }>("/api/auth/logout", {
    method: "POST",
  });
}

export async function fetchCurrentUser(): Promise<User | null> {
  const response = await fetch(`${API_BASE_URL}/api/auth/me`, {
    cache: "no-store",
    credentials: "include",
  });
  if (response.status === 401) {
    return null;
  }
  if (!response.ok) {
    throw new Error(`Помилка перевірки сесії (${response.status})`);
  }
  return response.json() as Promise<User>;
}

export async function fetchCategories(): Promise<Category[]> {
  return apiRequest<Category[]>("/api/categories");
}

export async function fetchMaterials(filters?: {
  category?: string;
  level?: TargetLevel;
}): Promise<MaterialSummary[]> {
  const params = new URLSearchParams();
  if (filters?.category) {
    params.set("category", filters.category);
  }
  if (filters?.level) {
    params.set("level", filters.level);
  }
  const query = params.toString();
  return apiRequest<MaterialSummary[]>(
    query ? `/api/materials?${query}` : "/api/materials"
  );
}

export async function fetchMaterialById(id: number): Promise<MaterialDetail> {
  return apiRequest<MaterialDetail>(`/api/materials/${id}`);
}

export async function fetchChatSessions(): Promise<ChatSession[]> {
  return apiRequest<ChatSession[]>("/api/chat/sessions");
}

export async function createChatSession(
  title?: string
): Promise<ChatSessionDetail> {
  return apiRequest<ChatSessionDetail>("/api/chat/sessions", {
    method: "POST",
    body: JSON.stringify(title ? { title } : {}),
  });
}

export async function fetchChatSession(
  sessionId: number
): Promise<ChatSessionDetail> {
  return apiRequest<ChatSessionDetail>(`/api/chat/sessions/${sessionId}`);
}

export async function deleteChatSession(sessionId: number): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/chat/sessions/${sessionId}`, {
    method: "DELETE",
    cache: "no-store",
    credentials: "include",
  });
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    throw new Error(
      extractErrorMessage(body, `Помилка видалення діалогу (${response.status})`)
    );
  }
}

export async function sendChatMessage(
  sessionId: number,
  content: string
): Promise<ChatTurn> {
  return apiRequest<ChatTurn>(`/api/chat/sessions/${sessionId}/messages`, {
    method: "POST",
    body: JSON.stringify({ content }),
  });
}

export async function fetchTests(filters?: {
  category?: string;
  level?: TargetLevel;
}): Promise<TestSummary[]> {
  const params = new URLSearchParams();
  if (filters?.category) {
    params.set("category", filters.category);
  }
  if (filters?.level) {
    params.set("level", filters.level);
  }
  const query = params.toString();
  return apiRequest<TestSummary[]>(query ? `/api/tests?${query}` : "/api/tests");
}

export async function fetchTestById(id: number): Promise<TestDetail> {
  return apiRequest<TestDetail>(`/api/tests/${id}`);
}

export async function startTestAttempt(
  testId: number,
  forceNew = false
): Promise<TestAttemptDetail> {
  return apiRequest<TestAttemptDetail>(`/api/tests/${testId}/attempts`, {
    method: "POST",
    body: JSON.stringify({ force_new: forceNew }),
  });
}

export async function fetchAttempts(
  testId?: number
): Promise<TestAttemptSummary[]> {
  const query = testId ? `?test_id=${testId}` : "";
  return apiRequest<TestAttemptSummary[]>(`/api/attempts${query}`);
}

export async function fetchAttemptById(
  attemptId: number
): Promise<TestAttemptDetail> {
  return apiRequest<TestAttemptDetail>(`/api/attempts/${attemptId}`);
}

export async function submitAttemptAnswer(
  attemptId: number,
  questionId: number,
  selectedIndex: number
): Promise<SubmitAnswerResult> {
  return apiRequest<SubmitAnswerResult>(`/api/attempts/${attemptId}/answers`, {
    method: "POST",
    body: JSON.stringify({
      question_id: questionId,
      selected_index: selectedIndex,
    }),
  });
}
