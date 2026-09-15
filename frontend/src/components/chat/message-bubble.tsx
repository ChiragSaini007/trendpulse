import ReactMarkdown from "react-markdown";
import { TrendCard } from "./trend-card";
import { FollowUpChips } from "./follow-up-chips";
import type { ChatMessage } from "@/lib/types";

const markdownComponents = {
  p: ({ children }: { children?: React.ReactNode }) => <p className="mb-3 last:mb-0">{children}</p>,
  strong: ({ children }: { children?: React.ReactNode }) => <strong className="font-semibold text-foreground">{children}</strong>,
  ul: ({ children }: { children?: React.ReactNode }) => <ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>,
  ol: ({ children }: { children?: React.ReactNode }) => <ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>,
  li: ({ children }: { children?: React.ReactNode }) => <li className="pl-1">{children}</li>,
  a: ({ children, href }: { children?: React.ReactNode; href?: string }) => (
    <a href={href} target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-foreground">
      {children}
    </a>
  ),
};

export function MessageBubble({
  message,
  onFollowUp,
}: {
  message: ChatMessage;
  onFollowUp: (query: string) => void;
}) {
  if (message.sender === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[75%] rounded-lg bg-accent px-3.5 py-2 text-sm">{message.text}</div>
      </div>
    );
  }

  if (message.blockedReason) {
    return (
      <div className="max-w-[85%] rounded-lg border border-border bg-card px-3.5 py-2.5 text-sm text-muted-foreground">
        {message.text}
      </div>
    );
  }

  return (
    <div className="max-w-[85%] space-y-3">
      <div className="text-sm leading-relaxed">
        {message.text ? (
          // The direct-answer lead-in (design.md: "bold, full weight" at the top) gets its
          // weight from a CSS first-child selector, not a pre-split raw string: an earlier
          // regex-based "split off the first sentence" approach broke whenever GPT's lead-in
          // ended in a colon rather than a period (a common pattern right before a list —
          // "there are a few emerging trends:") — the regex then swallowed the entire first
          // list item, **bold markdown and all**, into a plain-text bucket that never reached
          // ReactMarkdown, so literal ** characters showed up in production. Letting
          // ReactMarkdown parse the full text and styling only its first rendered paragraph
          // via `[&>p:first-child]` is robust to every lead-in shape GPT actually produces.
          <div className="text-foreground/90 [&>p:first-child]:font-semibold [&>p:first-child]:text-foreground">
            <ReactMarkdown components={markdownComponents}>{message.text}</ReactMarkdown>
            {message.isStreaming && <span className="animate-pulse">▍</span>}
          </div>
        ) : message.isStreaming ? (
          <span className="text-muted-foreground">Generating response…</span>
        ) : null}
      </div>

      {message.trends && message.trends.length > 0 && (
        <div className="grid gap-2 sm:grid-cols-2">
          {message.trends.map((t) => (
            <TrendCard key={t.trend_id} trend={t} />
          ))}
        </div>
      )}

      {message.soWhat && (
        <p className="border-l-2 border-border pl-2.5 text-xs italic text-muted-foreground">{message.soWhat}</p>
      )}

      {message.followUps && <FollowUpChips chips={message.followUps} onSelect={onFollowUp} />}
    </div>
  );
}
