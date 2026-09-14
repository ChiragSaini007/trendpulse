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

export interface ChatMessageRequest {
  workspace_id: string;
  user_id: string;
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
// must send the request body (workspace/user/message), so we parse `event:`/`data:` frames
// off the fetch() ReadableStream ourselves.
export async function streamChatMessage(req: ChatMessageRequest, handlers: ChatStreamHandlers, signal?: AbortSignal) {
  try {
    const response = await fetch(`${API}/chat/message`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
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
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const body = await response.text().catch(() => "");
    throw new Error(`${init?.method ?? "GET"} ${path} failed (${response.status}): ${body}`);
  }
  return response.json();
}

export const api = {
  getWorkspace: (workspaceId: string) => apiFetch(`/workspace/${workspaceId}`),
  createWorkspace: (body: {
    name: string;
    company: string;
    owner_user_id: string;
    owner_email: string;
    initial_categories: string[];
    tier?: string;
  }) => apiFetch<{ workspace_id: string }>("/workspace/create", { method: "POST", body: JSON.stringify(body) }),
  inviteMember: (workspaceId: string, body: { email: string; role: string; invited_by: string }) =>
    apiFetch(`/workspace/${workspaceId}/invite`, { method: "POST", body: JSON.stringify(body) }),
  updateMemberRole: (workspaceId: string, memberUserId: string, body: { role: string; requested_by: string }) =>
    apiFetch(`/workspace/${workspaceId}/member/${memberUserId}`, { method: "PATCH", body: JSON.stringify(body) }),
  removeMember: (workspaceId: string, memberUserId: string, requestedBy: string) =>
    apiFetch(`/workspace/${workspaceId}/member/${memberUserId}?requested_by=${encodeURIComponent(requestedBy)}`, {
      method: "DELETE",
    }),

  getUsage: (workspaceId: string, requestingUserId: string) =>
    apiFetch(`/usage/${workspaceId}?requesting_user_id=${encodeURIComponent(requestingUserId)}`),

  listApiKeys: (workspaceId: string) => apiFetch<{ keys: ApiKeyRow[] }>(`/api-keys/${workspaceId}`),
  createApiKey: (body: { workspace_id: string; name: string; created_by: string; is_mcp_key?: boolean }) =>
    apiFetch<{ key_id: string; name: string; key: string; key_prefix: string }>("/api-keys/create", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  revokeApiKey: (keyId: string) => apiFetch(`/api-keys/${keyId}`, { method: "DELETE" }),

  getBilling: (workspaceId: string) => apiFetch(`/billing/${workspaceId}`),
  upgradePlan: (workspaceId: string, body: { tier: string; requested_by: string }) =>
    apiFetch(`/billing/${workspaceId}/upgrade`, { method: "POST", body: JSON.stringify(body) }),
  purchaseTopUp: (workspaceId: string, body: { pack: string; requested_by: string }) =>
    apiFetch(`/billing/${workspaceId}/top-up`, { method: "POST", body: JSON.stringify(body) }),
  purchaseExtraCategory: (workspaceId: string, body: { category: string; requested_by: string }) =>
    apiFetch(`/billing/${workspaceId}/extra-category`, { method: "POST", body: JSON.stringify(body) }),

  testMcpConnection: (workspaceId: string, mcpKey: string) =>
    apiFetch(`/mcp/${workspaceId}/test`, { headers: { Authorization: `Bearer ${mcpKey}` } }),

  uploadCsv: async (file: File, uploadedBy: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("uploaded_by", uploadedBy);
    const response = await fetch(`${API}/admin/upload/submit`, { method: "POST", body: form });
    if (!response.ok) throw new Error(`Upload failed (${response.status})`);
    return response.json();
  },
  getUploadHistory: () => apiFetch<{ uploads: UploadHistoryRow[] }>("/admin/upload/history"),
};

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
