import { redirect } from "next/navigation";

// The real landing page ("/" per product.md's Pages table) is Phase 2 (post core-loop).
// For now the root redirects straight into the chat interface, the screen this pass is
// scoped to build.
export default function RootPage() {
  redirect("/chat");
}
