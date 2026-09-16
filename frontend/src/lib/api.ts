import type { FollowUpChip, TokenUsage, TrendCardData } from "./types";

// Empty string -> relative URLs, correct for production (Vercel Services routes /api/* and
// /health to the backend service on the same domain, no CORS needed — see vercel.json). Local
// dev overrides this via frontend/.env.local -> http://localhost:8000 (separate origin,
// backend's CORS in main.py allows it). Every backend route lives under /api/* specifically so
// it can never collide with a frontend page path (e.g. /workspace/invite is a real page —
// without this prefix, a naive /workspace/(.*) rewrite would swallow it into the backend's
// GET /workspace/{workspace_id}).
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";
const API = `${API_BASE_URL}/api`;

// Set once by <AuthTokenBridge/> (rendered near the root, inside ClerkProvider) — see that
// component for why this indirection exists instead of api.ts calling useAuth() directly.
let tokenGetter: (() => Promise<string | null>) | null = null;
export function setTokenGetter(fn: () => Promise<string | null>) {
  tokenGetter = fn;
}

export interface ChatMessageRequest {
  // No workspace_id/user_id — the backend derives identity from the verified Clerk session
  // token attached below, never from client-supplied fields.
  message: string;
  conversation_id?: string | null;
  category_scope?: string | null;
}

export interface ChatStreamHandlers {
  onRetrieval?: (trends: TrendCardData[]) => void;
  onDelta?: (text: string) => void;
  onWarning?: (message: string) => void;
  onOffTopic?: (message: string) => void;
  onClarifying?: (question: string) => void;
  onCategoryLocked?: (category: string, message: string) => void;
  onBlocked?: (reason: string, message: string, suspended?: boolean) => void;
  onDone?: (payload: {
    conversation_id: string;
    so_what: string;
    follow_ups: FollowUpChip[];
    trend_ids: string[];
    token_usage: TokenUsage;
  }) => void;
  onError?: (error: Error) => void;
}

// Manual SSE parsing — EventSource doesn't support POST, and the backend's chat endpoint
// must send the request body (message/conversation_id), so we parse `event:`/`data:` frames
// off the fetch() ReadableStream ourselves.
export async function streamChatMessage(req: ChatMessageRequest, handlers: ChatStreamHandlers, signal?: AbortSignal) {
  try {
    const token = await tokenGetter?.();
    const response = await fetch(`${API}/chat/message`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(req),
      signal,
    });

    if (!response.ok || !response.body) {
      throw new Error(`Chat request failed: ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        if (!frame.trim()) continue;
        const eventLine = frame.split("\n").find((l) => l.startsWith("event:"));
        const dataLine = frame.split("\n").find((l) => l.startsWith("data:"));
        if (!eventLine || !dataLine) continue;

        const event = eventLine.replace("event:", "").trim();
        const data = JSON.parse(dataLine.replace("data:", "").trim());

        switch (event) {
          case "retrieval":
            handlers.onRetrieval?.(data.trends);
            break;
          case "delta":
            handlers.onDelta?.(data.text);
            break;
          case "warning":
            handlers.onWarning?.(data.message);
            break;
          case "off_topic":
            handlers.onOffTopic?.(data.message);
            break;
          case "clarifying":
            handlers.onClarifying?.(data.question);
            break;
          case "category_locked":
            handlers.onCategoryLocked?.(data.category, data.message);
            break;
          case "blocked":
            handlers.onBlocked?.(data.reason, data.message, data.suspended);
            break;
          case "done":
            handlers.onDone?.(data);
            break;
        }
      }
    }
  } catch (err) {
    if ((err as Error).name !== "AbortError") {
      handlers.onError?.(err as Error);
    }
  }
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await tokenGetter?.();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  // Explicit headers (e.g. the MCP key's own Authorization in testMcpConnection) win over the
  // auto-attached Clerk session token — that call authenticates as an API key, not a session.
  Object.assign(headers, init?.headers ?? {});

  const response = await fetch(`${API}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    // FastAPI's HTTPException bodies are {"detail": "human-readable message"} — surface that
    // directly rather than the raw "POST /x failed (409): {...}" dump callers used to show
    // verbatim in the UI. Falls back to the raw body for non-JSON or shapeless error responses.
    let message = body;
    try {
      const parsed = JSON.parse(body);
      if (typeof parsed.detail === "string") message = parsed.detail;
    } catch {
      // not JSON — keep the raw body text
    }
    throw new Error(message || `Request failed (${response.status})`);
  }
  return response.json();
}

export interface CurrentUser {
  user_id: string;
  email: string;
  workspace_id: string | null;
  role: string | null;
}

export const api = {
  getMe: () => apiFetch<CurrentUser>("/me"),

  getWorkspace: (workspaceId: string) => apiFetch(`/workspace/${workspaceId}`),
  createWorkspace: (body: { name: string; company: string; initial_categories: string[]; tier?: string }) =>
    apiFetch<{ workspace_id: string }>("/workspace/create", { method: "POST", body: JSON.stringify(body) }),
  inviteMember: (workspaceId: string, body: { email: string; role: string }) =>
    apiFetch(`/workspace/${workspaceId}/invite`, { method: "POST", body: JSON.stringify(body) }),
  updateMemberRole: (workspaceId: string, memberUserId: string, body: { role: string }) =>
    apiFetch(`/workspace/${workspaceId}/member/${memberUserId}`, { method: "PATCH", body: JSON.stringify(body) }),
  removeMember: (workspaceId: string, memberUserId: string) =>
    apiFetch(`/workspace/${workspaceId}/member/${memberUserId}`, { method: "DELETE" }),

  getUsage: (workspaceId: string) => apiFetch(`/usage/${workspaceId}`),

  listApiKeys: (workspaceId: string) => apiFetch<{ keys: ApiKeyRow[] }>(`/api-keys/${workspaceId}`),
  createApiKey: (body: { name: string; is_mcp_key?: boolean }) =>
    apiFetch<{ key_id: string; name: string; key: string; key_prefix: string }>("/api-keys/create", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  revokeApiKey: (keyId: string) => apiFetch(`/api-keys/${keyId}`, { method: "DELETE" }),

  getBilling: (workspaceId: string) => apiFetch(`/billing/${workspaceId}`),
  upgradePlan: (workspaceId: string, body: { tier: string }) =>
    apiFetch(`/billing/${workspaceId}/upgrade`, { method: "POST", body: JSON.stringify(body) }),
  purchaseTopUp: (workspaceId: string, body: { pack: string }) =>
    apiFetch(`/billing/${workspaceId}/top-up`, { method: "POST", body: JSON.stringify(body) }),
  purchaseExtraCategory: (workspaceId: string, body: { category: string }) =>
    apiFetch(`/billing/${workspaceId}/extra-category`, { method: "POST", body: JSON.stringify(body) }),

  // MCP key auth, not a Clerk session — see apiFetch's header-merge note above.
  testMcpConnection: (workspaceId: string, mcpKey: string) =>
    apiFetch(`/mcp/${workspaceId}/test`, { headers: { Authorization: `Bearer ${mcpKey}` } }),

  generateReport: (body: {
    title?: string;
    category_scope: string[];
    lifecycle_stage_scope?: string[];
    audience?: string;
    tone?: string;
    format: string;
  }) =>
    apiFetch<{ report_id: string; status: string; error: string | null }>("/reports/generate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listReports: (workspaceId: string) => apiFetch<{ reports: Report[] }>(`/reports/${workspaceId}`),
  getReport: (workspaceId: string, reportId: string) => apiFetch<Report>(`/reports/${workspaceId}/${reportId}`),
  updateBrandGuideline: (workspaceId: string, body: { brand_name?: string; brand_tagline?: string; brand_tone?: string }) =>
    apiFetch(`/workspace/${workspaceId}/brand`, { method: "PATCH", body: JSON.stringify(body) }),

  uploadCsv: async (file: File) => {
    const token = await tokenGetter?.();
    const form = new FormData();
    form.append("file", file);
    const response = await fetch(`${API}/admin/upload/submit`, {
      method: "POST",
      body: form,
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    });
    if (!response.ok) throw new Error(`Upload failed (${response.status})`);
    return response.json();
  },
  getUploadHistory: () => apiFetch<{ uploads: UploadHistoryRow[] }>("/admin/upload/history"),
};

export interface Report {
  report_id: string;
  workspace_id: string;
  created_by: string;
  title: string;
  format: string;
  category_scope: string[];
  lifecycle_stage_scope: string[];
  audience: string | null;
  tone: string | null;
  status: string;
  gamma_url: string | null;
  export_url: string | null;
  error: string | null;
  total_tokens: number;
  created_at: string;
}

export interface ApiKeyRow {
  key_id: string;
  name: string;
  key_prefix: string;
  rate_limit_per_minute: number | null;
  is_mcp_key: boolean;
  last_used_at: string | null;
  revoked: boolean;
  created_at: string;
  created_by: string;
}

export interface UploadHistoryRow {
  upload_id: string;
  filename: string;
  uploaded_by: string;
  timestamp: string;
  status: string;
  ingested: number;
  updated: number;
  skipped: number;
  skip_reasons: string[];
}
