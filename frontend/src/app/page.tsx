import Link from "next/link";
import { SignInButton, SignUpButton, Show, UserButton } from "@clerk/nextjs";
import { Button } from "@/components/ui/button";
import { RequestDemoButton } from "@/components/request-demo-button";

const FEATURES = [
  {
    title: "Ask, don't dashboard",
    body: "A conversation, not a BI tool you have to learn. Ask what's trending, get a grounded answer with the data behind it.",
  },
  {
    title: "See it before it peaks",
    body: "Lifecycle-staged trends — Emerging, Accelerating, Peak, Decelerating — so you brief creators while a trend still has room to run.",
  },
  {
    title: "Grounded in real data, not guesses",
    body: "Every answer cites actual post counts, WoW velocity, hooks, and creators from a curated pool of 200,000 Instagram creators — never fabricated.",
  },
];

// No product screenshots per design.md — the UI hasn't been through its live critic-loop pass
// yet. Abstract, typography-led composition instead: a faint upward trend line stands in for
// "data" without claiming to be a real screen.
function TrendLine() {
  return (
    <svg viewBox="0 0 400 120" className="h-full w-full" preserveAspectRatio="none" aria-hidden>
      <polyline
        points="0,100 60,90 100,95 140,60 180,70 220,35 260,45 300,15 340,25 400,5"
        fill="none"
        stroke="var(--stage-emerging)"
        strokeWidth="1.5"
        strokeOpacity="0.35"
      />
    </svg>
  );
}

export default function LandingPage() {
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <header className="mx-auto flex max-w-5xl items-center justify-between px-6 py-5">
        <span className="text-sm font-semibold tracking-tight">TrendPulse</span>
        <div className="flex items-center gap-3">
          <Show when="signed-out">
            <SignInButton mode="modal">
              <Button size="sm" variant="outline">
                Sign in
              </Button>
            </SignInButton>
            <SignUpButton mode="modal">
              <Button size="sm">Get started</Button>
            </SignUpButton>
          </Show>
          <Show when="signed-in">
            <Link href="/chat">
              <Button size="sm" variant="outline">
                Go to app
              </Button>
            </Link>
            <UserButton />
          </Show>
        </div>
      </header>

      <section className="relative mx-auto flex max-w-5xl flex-col items-start justify-center px-6 pb-16 pt-8 sm:pt-20">
        <div className="pointer-events-none absolute inset-x-6 top-0 h-40 opacity-60">
          <TrendLine />
        </div>
        <h1 className="relative max-w-2xl text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
          Your competitors brief creators on trends that have already peaked. You won&apos;t.
        </h1>
        <p className="relative mt-4 max-w-xl text-sm text-muted-foreground sm:text-base">
          TrendPulse is a chat-based Instagram trend intelligence platform for brand managers —
          ask what&apos;s trending, which creators are activating it, and how it&apos;s performing,
          in plain language.
        </p>
        <div className="relative mt-6 flex gap-3">
          <RequestDemoButton />
          <Link href="/chat">
            <Button variant="outline">See it in action</Button>
          </Link>
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-6 pb-20">
        <div className="grid gap-4 sm:grid-cols-3">
          {FEATURES.map((f) => (
            <div key={f.title} className="rounded-lg border border-border p-5">
              <div className="text-sm font-medium">{f.title}</div>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground">{f.body}</p>
            </div>
          ))}
        </div>
        <p className="mt-8 text-center text-xs text-muted-foreground">
          Built for FMCG, D2C, and Beauty brand teams.
        </p>
      </section>
    </div>
  );
}
