"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Sidebar } from "./sidebar";
import { CategoryChips } from "./category-chips";
import { MessageBubble } from "./message-bubble";
import { ChatInput } from "./chat-input";
import { ChatEmptyState } from "./chat-empty-state";
import { ScrollArea } from "@/components/ui/scroll-area";
import { api, streamChatMessage } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";
import type { ChatMessage, Conversation, UsageMeters } from "@/lib/types";

interface WorkspaceInfo {
  name: string;
  unlocked_categories: string[];
  extra_categories: string[];
  queries_used_this_month: number;
  query_limit: number | null;
  tokens_used_this_month: number;
  token_budget: number;
}

const BLOCKED_COPY: Record<string, string> = {
  injection: "That query can't be processed. Please ask about Instagram trends.",
  query_limit: "You've used all your queries this month. Upgrade for more.",
  token_limit: "You've reached your monthly token budget. Top up or upgrade to continue.",
  rate_abuse: "Too many requests — please slow down.",
  suspended: "This account has been suspended. Contact your admin.",
};

function newConversation(id: string): Conversation {
  return { id, title: "New chat", categoryScope: null, messages: [] };
}

export function ChatPanel() {
  const { workspace_id: workspaceId } = useCurrentUser();
  const [workspace, setWorkspace] = useState<WorkspaceInfo | null>(null);
  const [conversations, setConversations] = useState<Record<string, Conversation>>({});
  const [order, setOrder] = useState<string[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [persistedIds, setPersistedIds] = useState<Set<string>>(new Set());
  const [categoryScope, setCategoryScope] = useState<string | null>(null);
  const [isSending, setIsSending] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);
  const [usage, setUsage] = useState<UsageMeters>({
    queriesUsed: 0,
    queryLimit: null,
    tokensUsed: 0,
    tokenBudget: 0,
  });

  useEffect(() => {
    if (!workspaceId) return;
    api.getWorkspace(workspaceId).then((w) => {
      const data = w as WorkspaceInfo;
      setWorkspace(data);
      setUsage({
        queriesUsed: data.queries_used_this_month,
        queryLimit: data.query_limit,
        tokensUsed: data.tokens_used_this_month,
        tokenBudget: data.token_budget,
      });
    });
  }, [workspaceId]);

  const activeConversation = activeId ? conversations[activeId] : null;
  const conversationList = useMemo(() => order.map((id) => conversations[id]).filter(Boolean), [order, conversations]);

  const patchConversation = useCallback((id: string, patch: (c: Conversation) => Conversation) => {
    setConversations((prev) => (prev[id] ? { ...prev, [id]: patch(prev[id]) } : prev));
  }, []);

  const patchLastMessage = useCallback(
    (id: string, patch: (m: ChatMessage) => ChatMessage) => {
      patchConversation(id, (c) => {
        if (c.messages.length === 0) return c;
        const messages = [...c.messages];
        messages[messages.length - 1] = patch(messages[messages.length - 1]);
        return { ...c, messages };
      });
    },
    [patchConversation]
  );

  const handleNewChat = () => {
    const id = crypto.randomUUID();
    setConversations((prev) => ({ ...prev, [id]: newConversation(id) }));
    setOrder((prev) => [id, ...prev]);
    setActiveId(id);
    setCategoryScope(null);
  };

  const rekeyConversation = (tempId: string, realId: string) => {
    if (tempId === realId) {
      setPersistedIds((prev) => new Set(prev).add(realId));
      return;
    }
    setConversations((prev) => {
      const { [tempId]: convo, ...rest } = prev;
      if (!convo) return prev;
      return { ...rest, [realId]: { ...convo, id: realId } };
    });
    setOrder((prev) => prev.map((id) => (id === tempId ? realId : id)));
    setActiveId((prev) => (prev === tempId ? realId : prev));
    setPersistedIds((prev) => new Set(prev).add(realId));
  };

  const handleSend = async (text: string) => {
    let id = activeId;
    if (!id) {
      id = crypto.randomUUID();
      setConversations((prev) => ({ ...prev, [id!]: newConversation(id!) }));
      setOrder((prev) => [id!, ...prev]);
      setActiveId(id);
    }
    const conversationId = id;
    const backendConversationId = persistedIds.has(conversationId) ? conversationId : null;

    const userMsg: ChatMessage = { id: crypto.randomUUID(), sender: "user", text };
    const assistantMsg: ChatMessage = { id: crypto.randomUUID(), sender: "assistant", text: "", isStreaming: true };
    patchConversation(conversationId, (c) => ({
      ...c,
      messages: [...c.messages, userMsg, assistantMsg],
      title: c.title === "New chat" ? text.slice(0, 60) : c.title,
    }));

    setIsSending(true);
    setWarning(null);

    // Defensive timeout: if the connection ever hangs (proxy/network weirdness) rather than
    // erroring cleanly, this aborts it after 90s so the input doesn't stay disabled forever —
    // reported live as "cannot ask another query" after a slow response, even though the
    // request had actually completed by then. The `finally` below is the real fix (it
    // guarantees isSending resets no matter how the request ends); this is extra insurance.
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 90_000);

    try {
      await streamChatMessage(
        {
          message: text,
          conversation_id: backendConversationId,
          category_scope: categoryScope,
        },
        {
          onRetrieval: (trends) => patchLastMessage(conversationId, (m) => ({ ...m, trends })),
          onDelta: (delta) => patchLastMessage(conversationId, (m) => ({ ...m, text: m.text + delta })),
          onWarning: (message) => setWarning(message),
          onOffTopic: (message) =>
            patchLastMessage(conversationId, (m) => ({ ...m, text: message, blockedReason: "off_topic", isStreaming: false })),
          onClarifying: (question) =>
            patchLastMessage(conversationId, (m) => ({ ...m, text: question, isClarifying: true, isStreaming: false })),
          onCategoryLocked: (_category, message) =>
            patchLastMessage(conversationId, (m) => ({ ...m, text: message, blockedReason: "category_locked", isStreaming: false })),
          onBlocked: (reason, message, suspended) => {
            patchLastMessage(conversationId, (m) => ({
              ...m,
              text: suspended ? BLOCKED_COPY.suspended : message || BLOCKED_COPY[reason] || message,
              blockedReason: (suspended ? "suspended" : reason) as ChatMessage["blockedReason"],
              isStreaming: false,
            }));
          },
          onDone: (payload) => {
            rekeyConversation(conversationId, payload.conversation_id);
            patchLastMessage(payload.conversation_id, (m) => ({
              ...m,
              soWhat: payload.so_what,
              followUps: payload.follow_ups,
              tokenUsage: payload.token_usage,
              isStreaming: false,
            }));
            setUsage((prev) => ({
              ...prev,
              queriesUsed: prev.queriesUsed + 1,
              tokensUsed: prev.tokensUsed + payload.token_usage.total_tokens,
            }));
          },
          onError: () =>
            patchLastMessage(conversationId, (m) => ({
              ...m,
              text: "Something went wrong reaching TrendPulse. Try again.",
              blockedReason: "injection",
              isStreaming: false,
            })),
        },
        controller.signal
      );
    } finally {
      clearTimeout(timeoutId);
      setIsSending(false);
    }
  };

  return (
    <div className="flex h-full w-full overflow-hidden">
      <Sidebar
        workspaceName={workspace?.name ?? "…"}
        conversations={conversationList}
        activeConversationId={activeId}
        usage={usage}
        onNewChat={handleNewChat}
        onSelectConversation={(id) => setActiveId(id)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <CategoryChips
          unlockedCategories={[...(workspace?.unlocked_categories ?? []), ...(workspace?.extra_categories ?? [])]}
          activeCategory={categoryScope}
          onSelect={setCategoryScope}
        />

        {!activeConversation || activeConversation.messages.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto px-4 py-6">
            <ChatEmptyState onSend={handleSend} disabled={isSending} usage={usage} />
          </div>
        ) : (
          <>
            <ScrollArea className="flex-1">
              <div className="mx-auto flex max-w-3xl flex-col gap-4 px-4 py-6">
                {activeConversation.messages.map((m) => (
                  <MessageBubble key={m.id} message={m} onFollowUp={handleSend} />
                ))}
              </div>
            </ScrollArea>

            {warning && (
              <div className="mx-4 mb-1 rounded-md border border-[var(--warn)]/40 bg-[var(--warn)]/10 px-3 py-1.5 text-xs text-[var(--warn)]">
                {warning}
              </div>
            )}

            <ChatInput onSend={handleSend} disabled={isSending} usage={usage} />
          </>
        )}
      </div>
    </div>
  );
}
