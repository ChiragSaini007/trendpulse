# design.md — TrendPulse Design System & Benchmark Analysis

Source of truth for visual direction, benchmark research, and per-screen critic scores.
Maintained throughout the build per `TrendPulse_Build_Prompt_v2.md`.

---

## Step 1 — Benchmark Analysis (written before any design)

### Perplexity AI
**Visual language:** Conversational answer engine. Serif/sans mix for readability, generous
line-height, answers rendered as structured cards with inline citation chips, not raw prose.
Clear separation between "the answer" and "the sources." Muted background, high-contrast text.

**Steal:** The pattern of a bold direct-answer line followed by structured supporting evidence
(their citation cards ≈ our trend cards). Follow-up question suggestions as a first-class UI
element after every answer, not an afterthought.

**Avoid:** Perplexity's UI is still consumer-leaning — rounded pill inputs, friendly copy tone,
a "cursor blinking in a search box" first-open feeling. TrendPulse needs a heavier, more
declarative posture: the tool should feel already-briefed, not like a search bar.

### Linear
**Visual language:** Near-black dark mode (#0C0C0E-class backgrounds, not pure black),
extremely disciplined typographic scale, tight but legible line-height, generous use of
1px hairline borders instead of shadows for separation, restrained color used only for status
(priority, state). Motion is fast and purposeful, never decorative.

**Steal:** The hairline-border-over-shadow philosophy. The discipline of a single accent hue
used sparingly for interactive/active state, everything else desaturated. Command-bar and
keyboard-first interaction feel (Enter to send fits this).

**Avoid:** Linear's information density is calibrated for engineers managing dozens of issues
at a glance — TrendPulse's chat is lower-density per-screen than a Linear issue list, so we
borrow the *material* (color, type, border) not the *layout density*.

### Rows
**Visual language:** Spreadsheet-as-product aesthetic — data treated as the hero, not
illustration. Clean grid alignment, monospace or tabular-figures for numbers, color used
functionally (delta up/down) rather than decoratively.

**Steal:** Tabular-nums for all metrics (post counts, WoW %, follower counts) so numbers align
vertically and feel authoritative. Functional, not decorative, color coding — this maps
directly onto our lifecycle-stage badge system.

**Avoid:** Rows is grid-first; we are conversation-first. Data structure should live *inside*
chat-native components (cards), not force the chat into a spreadsheet shell.

### Bloomberg Terminal
**Visual language:** Reference point for *density and authority*, not for direct aesthetic
copying (its actual UI is dated — amber-on-black, cramped). What we take is the *signal*:
a Bloomberg Terminal user trusts the tool because it looks like it costs money and holds
more information than it shows at first glance.

**Steal:** The confidence signal of density — real numbers, real percentages, no filler. A
professional tool doesn't apologize for showing data.

**Avoid:** Literal amber-on-black, cramped unreadable tables, non-existent whitespace. We
want Bloomberg's *authority*, delivered through 2026-grade typography and spacing, not
its literal 1990s visual execution.

### Granola
**Visual language:** AI-first professional tool, quiet and calm — soft off-white/dark
neutrals, AI output treated as a first-class document rather than a chat bubble, minimal
chrome around the actual content, strong but restrained typography.

**Steal:** Treating AI output as a *document/artifact* the user will reference again
(our trend cards, slide-over panel) rather than a disposable chat bubble that scrolls away.
The calm, low-chrome frame around content.

**Avoid:** Granola is optimized for a single continuous transcript; TrendPulse needs
persistent, re-referenceable structured cards, so we diverge into richer inline components.

### Brandwatch / Talkwalker (incumbents — what they get wrong)
**Visual language:** Legacy enterprise BI dashboards. Dense multi-widget grids, default
charting-library aesthetics (drop shadows, gradient-filled bars, 3D-ish pie charts), heavy
chrome (toolbars, nested tabs, modals-within-modals), generic corporate blue palettes,
information delivered as "go build your own dashboard" rather than "here's your answer."

**What they get wrong, specifically:**
1. They make the user assemble the insight (drag widgets, configure filters) instead of
   answering the question. TrendPulse's chat-first model is a direct rejection of this.
2. Default charting-library visuals (drop-shadowed bars, saturated multi-color palettes)
   read as generic SaaS, not as a premium analyst tool.
3. Navigation chrome (top nav + side nav + tab bars simultaneously) eats the screen before
   any data is shown. TrendPulse has no top nav at all in the chat interface.
4. Metrics are shown without narrative — numbers with no "so what." Every TrendPulse
   response ends with an explicit "so what" line for exactly this reason.

### Defined Aesthetic
TrendPulse is a **dark, hairline-bordered, typography-led intelligence console** — Linear's
material discipline applied to Perplexity's answer-first conversational structure, rendering
Rows-grade tabular data authority, with Bloomberg's confidence in density minus its clutter,
framed the way Granola frames AI output: as a document worth keeping, not a bubble that
scrolls away. No gradients, no drop shadows, no decorative color. Color is reserved entirely
for functional signal — lifecycle stage, delta direction, usage-meter threshold.

---

## Design Tokens (baseline — refined during critic loop)

**Color (dark mode only for v1 — brand managers work in this tool for hours):**
- `--bg-base`: `#0A0A0B`
- `--bg-surface`: `#111113`
- `--bg-elevated`: `#18181B`
- `--border-hairline`: `#27272A`
- `--text-primary`: `#F4F4F5`
- `--text-secondary`: `#A1A1AA`
- `--text-muted`: `#71717A`
- `--accent`: `#6366F1` (interactive/active state only)
- Lifecycle stage colors (from spec, non-negotiable):
  - Emerging `#22C55E` · Accelerating `#3B82F6` · Peak `#F97316` · Decelerating `#EF4444` · Stable `#6B7280`
- Usage meter: default `--accent`, ≥80% `#F59E0B` (amber), ≥95% inline warning banner

**Typography:**
- UI/body: Inter (system stack fallback)
- Numeric data: `font-variant-numeric: tabular-nums` everywhere a metric renders
- Scale: 13 / 14 / 16 / 20 / 28px — no larger, this is a data tool not a marketing page

**Radius:** Max 8px on any major container (hard rule from spec). Chips/badges may use full
pill radius since they are typographic, not containers.

**Elevation:** No drop shadows. Separation via 1px `--border-hairline` only.

---

## Step 2/3 — Per-Screen Critic Scores

Live critic loop (GPT-4o-mini vision on real screenshots) requires a running dev server and
an OpenAI key — deferred until credentials are available and the app can be rendered and
screenshotted. Screens below are built directly against the benchmark direction and design
tokens above. Scores will be filled in once the live loop runs.

| Screen | Status | Iterations | Score |
|---|---|---|---|
| Chat interface | Built against design direction | pending live critic | — /10 |
| Workspace & team management | Not started (post core-loop) | — | — |
| Usage dashboard | Not started (post core-loop) | — | — |
| API key management + MCP | Not started (post core-loop) | — | — |
| Billing & upgrade | Not started (post core-loop) | — | — |
| Admin CSV upload | Not started (post core-loop) | — | — |
| Landing page | Not started (post core-loop) | — | — |
| Login | Not started (post core-loop) | — | — |
| Settings | Not started (post core-loop) | — | — |
