import Image from "next/image";
import Link from "next/link";
import { SignInButton, SignUpButton, Show, UserButton } from "@clerk/nextjs";
import { Button } from "@/components/ui/button";
import { RequestDemoButton } from "@/components/request-demo-button";
import { ThemeToggle } from "@/components/theme-toggle";

const FEATURES = [
  {
    title: "Ask, don't dashboard",
    body: "Skip the BI tool you have to learn. Just ask what's trending, and get a straight answer with the data behind it.",
  },
  {
    title: "See it before it peaks",
    body: "Trends come lifecycle-staged — Emerging, Accelerating, Peak, Decelerating — so you can brief creators while there's still room to run.",
  },
  {
    title: "Grounded in real data, never guesses",
    body: "Every answer cites real post counts, WoW velocity, hooks, and creators from a curated pool of 200,000 Instagram creators.",
  },
];

const STATS = [
  { value: "200K+", label: "creators tracked", color: "var(--stage-emerging)" },
  { value: "7", label: "trend categories", color: "var(--stage-accelerating)" },
  { value: "Weekly", label: "data refresh", color: "var(--stage-peak)" },
];

export default function LandingPage() {
  return (
    <div className="min-h-dvh bg-background text-foreground">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <span className="text-sm font-semibold tracking-tight">TrendPulse</span>
        <div className="flex items-center gap-3">
          <ThemeToggle />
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

      <section className="mx-auto grid max-w-6xl items-center gap-10 px-6 pb-16 pt-8 sm:pt-16 lg:grid-cols-[1.1fr_0.9fr] lg:gap-6">
        <div className="flex flex-col items-start">
          <h1 className="max-w-xl text-4xl font-bold leading-[1.05] tracking-tight sm:text-6xl">
            Spot the trend before everyone else brief creators on it.
          </h1>
          <p className="mt-5 max-w-lg text-base text-muted-foreground sm:text-lg">
            TrendPulse is a chat-based Instagram trend intelligence platform for brand managers —
            ask what&apos;s trending, which creators are activating it, and how it&apos;s
            performing, in plain language.
          </p>
          <div className="mt-7 flex gap-3">
            <RequestDemoButton />
            <Link href="/chat">
              <Button variant="outline">See it in action</Button>
            </Link>
          </div>
        </div>
        <div className="relative aspect-[3/2] w-full overflow-hidden rounded-lg border border-border">
          <Image src="/hero.png" alt="" fill priority className="object-cover" />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-14">
        <div className="grid grid-cols-3 gap-4 rounded-lg border border-border bg-card px-6 py-6 sm:px-10 sm:py-8">
          {STATS.map((s) => (
            <div key={s.label} className="text-center">
              <div className="text-2xl font-bold tabular-nums sm:text-4xl" style={{ color: s.color }}>
                {s.value}
              </div>
              <div className="mt-1 text-xs text-muted-foreground sm:text-sm">{s.label}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-20">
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
