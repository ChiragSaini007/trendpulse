import { TrendCard } from "./trend-card";
import { FollowUpChips } from "./follow-up-chips";
import type { ChatMessage } from "@/lib/types";

function splitFirstSentence(text: string): [string, string] {
  const match = text.match(/^(.*?[.!?])(\s+|$)/);
  if (!match) return [text, ""];
  return [match[1], text.slice(match[0].length)];
}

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

  const [firstSentence, rest] = splitFirstSentence(message.text);

  return (
    <div className="max-w-[85%] space-y-3">
      <div className="text-sm leading-relaxed">
        {message.text ? (
          <>
            <span className="font-semibold text-foreground">{firstSentence}</span>
            <span className="text-foreground/90">{rest}</span>
          </>
        ) : message.isStreaming ? (
          <span className="text-muted-foreground">Thinking…</span>
        ) : null}
        {message.isStreaming && message.text && <span className="animate-pulse">▍</span>}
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
