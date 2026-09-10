import ReactMarkdown from "react-markdown";
import { TrendCard } from "./trend-card";
import { FollowUpChips } from "./follow-up-chips";
import type { ChatMessage } from "@/lib/types";

function splitFirstSentence(text: string): [string, string] {
  const match = text.match(/^(.*?[.!?])(\s+|$)/);
  if (!match) return [text, ""];
  return [match[1], text.slice(match[0].length)];
}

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

  // The direct-answer sentence (design.md: "bold, full weight" at the top) is the plain-prose
  // lead-in GPT-4o writes before any markdown structure kicks in (numbered lists, etc.) — split
  // it off and bold it directly rather than relying on markdown's own emphasis syntax, since the
  // model doesn't reliably wrap that first sentence in ** itself.
  const [firstSentence, rest] = splitFirstSentence(message.text);

  return (
    <div className="max-w-[85%] space-y-3">
      <div className="text-sm leading-relaxed">
        {message.text ? (
          <>
            <p className="mb-3 font-semibold text-foreground">
              {firstSentence}
              {message.isStreaming && !rest && <span className="animate-pulse">▍</span>}
            </p>
            <div className="text-foreground/90">
              <ReactMarkdown components={markdownComponents}>{rest}</ReactMarkdown>
              {message.isStreaming && rest && <span className="animate-pulse">▍</span>}
            </div>
          </>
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
