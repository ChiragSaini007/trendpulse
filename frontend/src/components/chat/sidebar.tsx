"use client";

import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { UsageMeter } from "./usage-meter";
import { cn } from "@/lib/utils";
import type { Conversation, UsageMeters } from "@/lib/types";

interface SidebarProps {
  workspaceName: string;
  conversations: Conversation[];
  activeConversationId: string | null;
  usage: UsageMeters;
  onNewChat: () => void;
  onSelectConversation: (id: string) => void;
}

export function Sidebar({
  workspaceName,
  conversations,
  activeConversationId,
  usage,
  onNewChat,
  onSelectConversation,
}: SidebarProps) {
  // Show whichever gate is more depleted first, per spec.
  const queryPct = usage.queryLimit ? usage.queriesUsed / usage.queryLimit : 0;
  const tokenPct = usage.tokensUsed / usage.tokenBudget;
  const meters =
    queryPct >= tokenPct
      ? [
          { label: "Queries", used: usage.queriesUsed, limit: usage.queryLimit },
          { label: "Tokens", used: usage.tokensUsed, limit: usage.tokenBudget },
        ]
      : [
          { label: "Tokens", used: usage.tokensUsed, limit: usage.tokenBudget },
          { label: "Queries", used: usage.queriesUsed, limit: usage.queryLimit },
        ];

  const nearLimit = Math.max(queryPct, tokenPct) >= 0.95;

  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-border bg-sidebar">
      <div className="border-b border-border px-4 py-3">
        <div className="text-xs uppercase tracking-wide text-muted-foreground">Workspace</div>
        <div className="mt-0.5 truncate text-sm font-medium">{workspaceName}</div>
      </div>

      <div className="px-3 pt-3">
        <Button onClick={onNewChat} size="sm" className="w-full justify-start gap-2">
          <Plus className="size-4" />
          New chat
        </Button>
      </div>

      <ScrollArea className="flex-1 px-2 py-3">
        <div className="flex flex-col gap-0.5">
          {conversations.length === 0 && (
            <p className="px-2 py-4 text-xs text-muted-foreground">
              No conversations yet — ask something to get started.
            </p>
          )}
          {conversations.map((c) => (
            <button
              key={c.id}
              onClick={() => onSelectConversation(c.id)}
              className={cn(
                "truncate rounded-md px-2 py-1.5 text-left text-sm transition-colors",
                c.id === activeConversationId
                  ? "bg-accent text-foreground"
                  : "text-muted-foreground hover:bg-accent/50 hover:text-foreground"
              )}
            >
              {c.title}
            </button>
          ))}
        </div>
      </ScrollArea>

      <div className="space-y-2 border-t border-border px-4 py-3">
        {meters.map((m) => (
          <UsageMeter key={m.label} label={m.label} used={m.used} limit={m.limit} />
        ))}
        {nearLimit && (
          <p className="text-xs leading-snug text-[var(--warn)]">
            You&apos;re close to your monthly limit. This query may use your remaining budget.
          </p>
        )}
      </div>
    </aside>
  );
}
