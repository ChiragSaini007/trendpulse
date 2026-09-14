"use client";

import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";

// Real Clerk auth needs NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY / CLERK_SECRET_KEY (backend/.env,
// frontend/.env.local) — not provided yet, so wiring @clerk/nextjs now (middleware, providers)
// would risk breaking every route behind an unconfigured auth check. Every page in this app
// already runs against a placeholder dev-session identity (DEV_WORKSPACE_ID/DEV_USER_ID in
// lib/dev-session.ts), so this page is a clean swap-in point: once Clerk keys exist, replace
// this file with <SignIn /> from @clerk/nextjs and wrap the app in <ClerkProvider>, then
// replace dev-session's constants with the real session's workspace/user id.
export default function LoginPage() {
  const router = useRouter();

  return (
    <div className="flex min-h-dvh items-center justify-center bg-background px-4">
      <div className="w-full max-w-sm space-y-4 rounded-lg border border-border bg-card p-6">
        <div className="text-center">
          <div className="text-sm font-semibold tracking-tight">TrendPulse</div>
          <p className="mt-1 text-xs text-muted-foreground">
            Real sign-in isn&apos;t wired up yet — this build runs against a fixed dev workspace.
          </p>
        </div>
        <Button className="w-full" size="sm" onClick={() => router.push("/chat")}>
          Continue as dev user
        </Button>
      </div>
    </div>
  );
}
