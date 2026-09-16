"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Building2 } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { PageHeader } from "@/components/page-header";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useCurrentUser } from "@/lib/current-user-context";

interface Member {
  user_id: string;
  email: string;
  role: string;
}

interface WorkspaceData {
  workspace_id: string;
  name: string;
  company: string;
  tier: string;
  unlocked_categories: string[];
  members: Member[];
  seat_limit: number | null;
}

const ROLES = ["owner", "analyst", "viewer"];

export default function WorkspacePage() {
  const { workspace_id: workspaceId, user_id: userId, role } = useCurrentUser();
  const [data, setData] = useState<WorkspaceData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!workspaceId) return;
    api
      .getWorkspace(workspaceId)
      .then((d) => setData(d as WorkspaceData))
      .catch((e) => setError(e.message));
  };
  useEffect(load, [workspaceId]);

  const isOwner = role === "owner";

  const changeRole = async (memberId: string, newRole: string) => {
    if (!workspaceId) return;
    await api.updateMemberRole(workspaceId, memberId, { role: newRole });
    load();
  };

  const remove = async (memberId: string) => {
    if (!workspaceId) return;
    await api.removeMember(workspaceId, memberId);
    load();
  };

  if (error) {
    return (
      <AppShell>
        <div className="p-6 text-sm text-destructive">{error}</div>
      </AppShell>
    );
  }
  if (!data) {
    return (
      <AppShell>
        <div className="p-6 text-sm text-muted-foreground">Just a moment…</div>
      </AppShell>
    );
  }

  const atSeatLimit = data.seat_limit !== null && data.members.length >= data.seat_limit;

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
        <div className="flex items-center justify-between">
          <PageHeader icon={Building2} title={data.name} subtitle={data.company} />
          <span className="rounded-full border border-border px-2.5 py-1 text-xs capitalize text-muted-foreground">
            {data.tier}
          </span>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-2 text-sm font-medium">Unlocked categories</div>
          <div className="flex flex-wrap gap-1.5">
            {data.unlocked_categories.map((c) => (
              <span key={c} className="rounded-md border border-border px-2 py-0.5 text-xs text-muted-foreground">
                {c}
              </span>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-card p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-medium">
              Members{" "}
              <span className="font-normal text-muted-foreground">
                ({data.members.length}{data.seat_limit !== null ? ` / ${data.seat_limit}` : ""} seats)
              </span>
            </span>
            {isOwner &&
              (atSeatLimit ? (
                <Button
                  size="sm"
                  variant="outline"
                  disabled
                  title={`This workspace is at its ${data.seat_limit}-seat limit — upgrade to invite more`}
                >
                  Invite member
                </Button>
              ) : (
                <Link href="/workspace/invite">
                  <Button size="sm" variant="outline">
                    Invite member
                  </Button>
                </Link>
              ))}
          </div>
          <div className="space-y-2">
            {data.members.map((m) => (
              <div key={m.user_id} className="flex items-center justify-between text-sm">
                <span>{m.email}</span>
                <div className="flex items-center gap-2">
                  {isOwner && m.user_id !== userId ? (
                    <>
                      <select
                        value={m.role}
                        onChange={(e) => changeRole(m.user_id, e.target.value)}
                        className="rounded-md border border-border bg-transparent px-2 py-1 text-xs capitalize outline-none"
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r} className="bg-background">
                            {r}
                          </option>
                        ))}
                      </select>
                      <Button size="sm" variant="ghost" className="text-destructive hover:text-destructive" onClick={() => remove(m.user_id)}>
                        Remove
                      </Button>
                    </>
                  ) : (
                    <span className="rounded-full border border-border px-2 py-0.5 text-xs capitalize text-muted-foreground">
                      {m.role}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
