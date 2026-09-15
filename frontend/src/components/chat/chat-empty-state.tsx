"use client";

import { useRef, useState } from "react";
import { ArrowUp, Sparkles, TrendingUp, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { UsageMeters } from "@/lib/types";

interface Suggestion {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  query: string;
}

const SUGGESTIONS: Suggestion[] = [
  {
    icon: Sparkles,
    title: "What's emerging",
    query: "What's emerging in Beauty this week?",
  },
  {
    icon: TrendingUp,
    title: "Compare formats",
    query: "Compare Cultural Dance Reels vs Romantic Vows",
  },
  {
    icon: Users,
    title: "Find creators",
    query: "Which creators are activating Glass Skin Routine?",
  },
];

interface ChatEmptyStateProps {
  onSend: (text: string) => void;
  disabled?: boolean;
  usage: UsageMeters;
}

export function ChatEmptyState({ onSend, disabled, usage }: ChatEmptyStateProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  const submit = (text?: string) => {
    const trimmed = (text ?? value).trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
    if (ref.current) ref.current.style.height = "auto";
  };

  const remainingQueries = usage.queryLimit !== null ? usage.queryLimit - usage.queriesUsed : null;

  return (
    <div className="mx-auto w-full max-w-2xl px-4">
      <h1 className="mb-6 text-center text-2xl font-semibold tracking-tight">What&apos;s trending today?</h1>

      <div className="rounded-xl border border-border bg-card px-4 pt-3 pb-2 shadow-sm focus-within:border-primary/50">
        <textarea
          ref={ref}
          rows={2}
          value={value}
          disabled={disabled}
          placeholder="Ask about what's trending on Instagram…"
          onChange={(e) => {
            setValue(e.target.value);
            e.target.style.height = "auto";
            e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
          className="max-h-48 w-full resize-none bg-transparent text-sm outline-none placeholder:text-muted-foreground"
        />
        <div className="flex items-center justify-end pt-1">
          <Button size="icon" className="size-8 shrink-0" disabled={disabled || !value.trim()} onClick={() => submit()}>
            {disabled ? (
              <span className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
            ) : (
              <ArrowUp className="size-4" />
            )}
          </Button>
        </div>
      </div>
      <div className="mt-1.5 flex justify-between px-1 text-[11px] text-muted-foreground">
        <span>Enter to send · Shift+Enter for new line</span>
        {remainingQueries !== null && <span className="tabular-nums">{remainingQueries} queries left this month</span>}
      </div>

      <div className="mt-8">
        <div className="mb-2.5 flex items-center gap-1.5 text-xs text-muted-foreground">
          <Sparkles className="size-3.5" />
          See what TrendPulse can do
        </div>
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
          {SUGGESTIONS.map((s) => (
            <button
              key={s.title}
              onClick={() => submit(s.query)}
              disabled={disabled}
              className="flex flex-col items-start gap-2 rounded-lg border border-border bg-card p-3 text-left transition-colors hover:border-foreground/30 disabled:opacity-50"
            >
              <div className="flex w-full items-center justify-between">
                <s.icon className="size-4 text-primary" />
                <span className="rounded-full border border-border px-2 py-0.5 text-[10px] text-muted-foreground">Try</span>
              </div>
              <div className="text-xs font-medium text-foreground">{s.title}</div>
              <div className="text-[11px] leading-snug text-muted-foreground">{s.query}</div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
