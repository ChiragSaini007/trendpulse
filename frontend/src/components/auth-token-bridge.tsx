"use client";

import { useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { setTokenGetter } from "@/lib/api";

// api.ts's fetch helpers are plain async functions, not hooks, so they can't call useAuth()
// themselves. This bridges the two: a client component (rendered once, near the root, inside
// ClerkProvider) hands its getToken function to a module-level slot in api.ts, which every
// request reads from. Simpler than threading a token through every api.* call site.
export function AuthTokenBridge() {
  const { getToken } = useAuth();

  useEffect(() => {
    setTokenGetter(getToken);
  }, [getToken]);

  return null;
}
