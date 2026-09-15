"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";

export default function InviteMemberPage() {
  const router = useRouter();
  const { workspace_id: workspaceId } = useCurrentUser();
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("analyst");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    if (!workspaceId) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.inviteMember(workspaceId, { email, role });
      router.push("/workspace");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-md space-y-4 px-4 py-6">
        <h1 className="text-lg font-semibold">Invite a team member</h1>
        <p className="text-xs text-muted-foreground">
          No email service is connected yet, so this doesn&apos;t send an invite email — share
          the sign-up link with them yourself. They&apos;ll join this workspace automatically
          the first time they sign up, as long as they use this exact email address.
        </p>

        <div className="space-y-3 rounded-lg border border-border bg-card p-4">
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="teammate@company.com"
              className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none placeholder:text-muted-foreground focus:border-primary/50"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">Role</label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full rounded-md border border-border bg-transparent px-3 py-1.5 text-sm outline-none"
            >
              <option value="analyst" className="bg-background">Analyst — chat + export</option>
              <option value="viewer" className="bg-background">Viewer — read-only chat</option>
            </select>
          </div>
          {error && <p className="text-xs text-destructive">{error}</p>}
          <Button size="sm" disabled={!email.trim() || submitting} onClick={submit}>
            {submitting ? "Inviting…" : "Send invite"}
          </Button>
        </div>
      </div>
    </AppShell>
  );
}
