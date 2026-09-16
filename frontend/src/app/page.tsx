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
    body: "Every answer cites real post counts, WoW velocity, hooks, and creators from a curated pool of over 1 million Instagram creators.",
  },
];

const STATS = [
  { value: "1M+", label: "creators tracked", color: "var(--stage-emerging)" },
  { value: "Multiple", label: "categories tracked", color: "var(--stage-accelerating)" },
  { value: "Daily", label: "data refresh", color: "var(--stage-peak)" },
];

const HOW_IT_WORKS = [
  {
    step: "1",
    title: "Ask",
    body: "Type what you want to know in plain language — no dashboard, no filters to learn.",
  },
  {
    step: "2",
    title: "Get a grounded answer",
    body: "Every answer cites real post counts, WoW velocity, hooks, and creators — never a guess.",
  },
  {
    step: "3",
    title: "Brief creators before it peaks",
    body: "See exactly where a trend sits in its lifecycle, and move while there's still room to run.",
  },
];

const PAST_CLIENTS = [
  { name: "Shein India", logo: "/logos/shein.svg" },
  { name: "HUL", logo: "/logos/hul.svg" },
  { name: "Myntra", logo: "/logos/myntra.svg" },
  { name: "H&M", logo: "/logos/hm.svg" },
  { name: "L'Oréal", logo: "/logos/loreal.svg" },
];

const FAQ = [
  {
    q: "What platform does TrendPulse cover?",
    a: "Instagram, today. Every trend is grounded in real post counts, engagement, hooks, and creators — nothing fabricated or extrapolated from another platform.",
  },
  {
    q: "What categories can I track?",
    a: "Beauty & Personal Care, Fashion, Food & Nutrition, Home & Decor, Health & Wellness, Travel, and Entertainment & Lifestyle. How many you can track at once depends on your plan.",
  },
  {
    q: "How is this different from a social listening dashboard?",
    a: "You ask a question and get a straight answer, not a dashboard you have to learn to query. Structured trend data still backs every answer — you just don't have to go dig for it.",
  },
  {
    q: "Can I turn what I find into a shareable report?",
    a: "Yes — Professional and Enterprise plans include Generate Report, which turns any set of trends into a polished document or presentation in a couple of clicks.",
  },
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
          {/* eslint-disable-next-line @next/next/no-img-element -- next/image's optimizer endpoint
              intermittently served a blank/broken result for this asset; a plain <img>, same
              pattern TrendCard already uses reliably, sidesteps that caching layer entirely. */}
          <img src="/hero.png" alt="" className="absolute inset-0 size-full object-cover" />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-10">
        <p className="text-center text-[11px] uppercase tracking-wide text-muted-foreground">
          Trends previously managed for teams at
        </p>
        <div className="mt-5 flex flex-wrap items-center justify-center gap-x-10 gap-y-4">
          {PAST_CLIENTS.map((c) => (
            // eslint-disable-next-line @next/next/no-img-element -- external SVG logos, not a next/image-optimizable local asset set
            <img
              key={c.name}
              src={c.logo}
              alt={c.name}
              className="h-5 w-auto opacity-50 grayscale transition-opacity hover:opacity-90 dark:invert sm:h-6"
            />
          ))}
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
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-20">
        <h2 className="text-center text-2xl font-bold tracking-tight sm:text-3xl">How it works</h2>
        <div className="mt-10 grid gap-8 sm:grid-cols-3">
          {HOW_IT_WORKS.map((s) => (
            <div key={s.step} className="flex flex-col items-start">
              <div className="flex size-9 items-center justify-center rounded-full bg-primary text-sm font-bold text-primary-foreground">
                {s.step}
              </div>
              <div className="mt-3 text-sm font-medium">{s.title}</div>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{s.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-20">
        <h2 className="text-center text-2xl font-bold tracking-tight sm:text-3xl">
          See it before you use it
        </h2>
        <p className="mx-auto mt-2 max-w-md text-center text-sm text-muted-foreground">
          The actual chat interface — grounded answers, lifecycle-staged trend cards, and real
          imagery, every time.
        </p>
        <div className="relative mt-8 aspect-[16/10] w-full overflow-hidden rounded-lg border border-border">
          {/* eslint-disable-next-line @next/next/no-img-element -- see hero image note above */}
          <img
            src="/product-preview.png"
            alt="TrendPulse chat interface showing trend cards"
            className="absolute inset-0 size-full object-cover object-top"
          />
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-20">
        <h2 className="text-center text-2xl font-bold tracking-tight sm:text-3xl">
          Frequently asked
        </h2>
        <div className="mx-auto mt-8 max-w-2xl divide-y divide-border rounded-lg border border-border">
          {FAQ.map((f) => (
            <div key={f.q} className="p-5">
              <div className="text-sm font-medium">{f.q}</div>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{f.a}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 pb-20">
        <div className="flex flex-col items-center rounded-lg border border-border bg-card px-6 py-12 text-center">
          <h2 className="max-w-lg text-2xl font-bold tracking-tight sm:text-3xl">
            Stop briefing creators on trends that already peaked.
          </h2>
          <div className="mt-6 flex gap-3">
            <RequestDemoButton />
            <Link href="/chat">
              <Button variant="outline">See it in action</Button>
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-border">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-6 py-8 text-xs text-muted-foreground sm:flex-row">
          <span>TrendPulse — Instagram trend intelligence for brand managers.</span>
          <span>&copy; {new Date().getFullYear()} TrendPulse. All rights reserved.</span>
        </div>
      </footer>
    </div>
  );
}
