"use client";

import { useRef, useState } from "react";
import { ArrowUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { UsageMeters } from "@/lib/types";

interface ChatInputProps {
  onSend: (text: string) => void;
  disabled?: boolean;
  usage: UsageMeters;
}

export function ChatInput({ onSend, disabled, usage }: ChatInputProps) {
  const [value, setValue] = useState("");
  const [focused, setFocused] = useState(false);
  const ref = useRef<HTMLTextAreaElement>(null);

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
    if (ref.current) ref.current.style.height = "auto";
  };

  const remainingQueries = usage.queryLimit !== null ? usage.queryLimit - usage.queriesUsed : null;

  return (
    <div className="border-t border-border bg-background px-4 py-3">
      <div className="mx-auto max-w-3xl">
        <div className="flex items-end gap-2 rounded-lg border border-border bg-card px-3 py-2 focus-within:border-primary/50">
          <textarea
            ref={ref}
            rows={1}
            value={value}
            disabled={disabled}
            placeholder={disabled ? "Generating response…" : "Ask anything about what's trending on Instagram..."}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            onChange={(e) => {
              setValue(e.target.value);
              e.target.style.height = "auto";
              e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit();
              }
            }}
            className="max-h-40 flex-1 resize-none bg-transparent text-sm outline-none placeholder:text-muted-foreground"
          />
          <Button size="icon" className="size-8 shrink-0" disabled={disabled || !value.trim()} onClick={submit}>
            {disabled ? (
              <span className="size-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />
            ) : (
              <ArrowUp className="size-4" />
            )}
          </Button>
        </div>
        <div className="mt-1.5 flex h-4 justify-between px-1 text-[11px] text-muted-foreground">
          <span>{disabled ? "TrendPulse is thinking — this can take up to 30s for detailed answers" : "Enter to send · Shift+Enter for new line"}</span>
          {!disabled && focused && remainingQueries !== null && (
            <span className="tabular-nums">{remainingQueries} queries left this month</span>
          )}
        </div>
      </div>
    </div>
  );
}
