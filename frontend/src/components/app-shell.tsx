"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { UserButton } from "@clerk/nextjs";
import {
  MessageSquare,
  FileText,
  Building2,
  Activity,
  KeyRound,
  Plug,
  CreditCard,
  UploadCloud,
  Settings as SettingsIcon,
} from "lucide-react";
import { useCurrentUser } from "@/lib/current-user-context";
import { cn } from "@/lib/utils";
import { ThemeToggle } from "@/components/theme-toggle";

const NAV_ITEMS = [
  { href: "/chat", label: "Chat", icon: MessageSquare },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/workspace", label: "Workspace", icon: Building2 },
  { href: "/usage", label: "Usage", icon: Activity },
  { href: "/api-keys", label: "API Keys", icon: KeyRound },
  { href: "/mcp", label: "MCP", icon: Plug },
  { href: "/billing", label: "Billing", icon: CreditCard },
  { href: "/admin/upload", label: "Admin", icon: UploadCloud, ownerOnly: true },
  { href: "/settings", label: "Settings", icon: SettingsIcon },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { role } = useCurrentUser();

  return (
    <div className="flex h-dvh w-full flex-col">
      <header className="flex h-12 shrink-0 items-center gap-1 border-b border-border px-4">
        <Link href="/" className="mr-4 text-sm font-semibold tracking-tight">
          TrendPulse
        </Link>
        <nav className="flex flex-1 items-center gap-1 overflow-x-auto">
          {NAV_ITEMS.filter((item) => !item.ownerOnly || role === "owner").map((item) => {
            const active = pathname === item.href || (item.href !== "/chat" && pathname?.startsWith(item.href));
            const Icon = item.icon;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1 text-xs transition-colors",
                  active ? "bg-accent text-foreground" : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Icon className="size-3.5" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <ThemeToggle />
        <UserButton />
      </header>
      <main className="min-h-0 flex-1 overflow-y-auto">{children}</main>
    </div>
  );
}
