export interface TrendCardData {
  trend_id: string;
  trend_name: string;
  lifecycle_stage: string;
  category: string | null;
  post_count: number;
  unique_creators: number;
  velocity_volume_WoW: number | null;
  velocity_engagement_WoW: number | null;
  top_hook: string | null;
  top_creators: string[];
}

export interface FollowUpChip {
  label: string;
  query: string;
}

export interface TokenUsage {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
}

export type MessageSender = "user" | "assistant";

export interface ChatMessage {
  id: string;
  sender: MessageSender;
  text: string;
  trends?: TrendCardData[];
  soWhat?: string;
  followUps?: FollowUpChip[];
  blockedReason?: "injection" | "off_topic" | "query_limit" | "token_limit" | "rate_abuse" | "suspended" | "category_locked";
  isClarifying?: boolean;
  isStreaming?: boolean;
  tokenUsage?: TokenUsage;
}

export interface Conversation {
  id: string;
  title: string;
  categoryScope: string | null;
  messages: ChatMessage[];
}

export interface UsageMeters {
  queriesUsed: number;
  queryLimit: number | null; // null = unlimited (Enterprise)
  tokensUsed: number;
  tokenBudget: number;
}
