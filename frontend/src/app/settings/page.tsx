"use client";

import { useEffect, useState } from "react";
import { Settings as SettingsIcon } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { useCurrentUser } from "@/lib/current-user-context";

const NOTIF_KEY = "trendpulse_notify_weekly_digest";

export default function SettingsPage() {
  const { email, role } = useCurrentUser();
  const [weeklyDigest, setWeeklyDigest] = useState(true);

  useEffect(() => {
    // Syncing from an external, client-only store (localStorage) on mount — not derivable
    // state, so this is the legitimate case the set-state-in-effect rule allows for.
    const stored = localStorage.getItem(NOTIF_KEY);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (stored !== null) setWeeklyDigest(stored === "true");
  }, []);

  const toggle = () => {
    const next = !weeklyDigest;
    setWeeklyDigest(next);
    localStorage.setItem(NOTIF_KEY, String(next));
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-2xl space-y-6 px-4 py-6">
        <PageHeader icon={SettingsIcon} title="Settings" />

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Profile</div>
          <div className="text-sm text-foreground">{email}</div>
          <div className="mt-0.5 text-xs capitalize text-muted-foreground">{role}</div>
          <p className="mt-2 text-[11px] text-muted-foreground">
            Manage your name, email, and password from the account menu in the top-right corner.
          </p>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 text-sm font-medium">Notifications</div>
          <button
            onClick={toggle}
            className="flex w-full items-center justify-between rounded-md border border-border px-3 py-2 text-sm"
          >
            <span>Weekly trend digest email</span>
            <span
              className={`relative h-5 w-9 shrink-0 rounded-full transition-colors ${weeklyDigest ? "bg-primary" : "bg-secondary"}`}
            >
              <span
                className={`absolute top-0.5 size-4 rounded-full bg-background transition-transform ${weeklyDigest ? "translate-x-4" : "translate-x-0.5"}`}
              />
            </span>
          </button>
          <p className="mt-2 text-[11px] text-muted-foreground">
            Preference stored locally for now — wiring this to actual email delivery needs an
            email provider, not yet configured.
          </p>
        </div>
      </div>
    </AppShell>
  );
}
