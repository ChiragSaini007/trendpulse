import type { ClerkAppearanceTheme } from "@clerk/shared/types";

// Mirrors our shadcn/globals.css tokens instead of installing @clerk/ui's bundled shadcn theme
// — that package pulls in Solana wallet-adapter dependencies (crypto wallet sign-in buttons we
// don't use) with a moderate DoS CVE in a transitive dependency (stream-json). Referencing our
// own CSS custom properties achieves the same "match the design system" goal without adding
// that dependency, and stays in sync automatically if the tokens in globals.css ever change.
export const clerkAppearance: ClerkAppearanceTheme = {
  variables: {
    colorPrimary: "var(--primary)",
    colorBackground: "var(--background)",
    colorForeground: "var(--foreground)",
    colorMutedForeground: "var(--muted-foreground)",
    colorInput: "var(--card)",
    colorInputForeground: "var(--foreground)",
    colorNeutral: "var(--foreground)",
    colorDanger: "var(--destructive)",
    colorSuccess: "var(--stage-emerging)",
    colorWarning: "var(--warn)",
    borderRadius: "0.5rem",
    fontFamily: "var(--font-sans)",
  },
  elements: {
    card: "border border-border shadow-none bg-card",
    headerTitle: "text-foreground",
    headerSubtitle: "text-muted-foreground",
    socialButtonsBlockButton: "border border-border",
    dividerLine: "bg-border",
    dividerText: "text-muted-foreground",
    formFieldInput: "border border-border bg-background",
    footerActionLink: "text-primary",
  },
};
