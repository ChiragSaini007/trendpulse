import type { FollowUpChip, TokenUsage, TrendCardData } from "./types";

// Empty string -> relative URLs, correct for production (Vercel Services routes /chat/*,
// /admin/*, /health to the backend service on the same domain, no CORS needed). Local dev
// overrides this via frontend/.env.local -> http://localhost:8000 (separate origin, backend's
// CORS in main.py allows it).
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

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
    const response = await fetch(`${API_BASE_URL}/chat/message`, {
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
