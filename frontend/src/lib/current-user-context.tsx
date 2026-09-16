"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { usePathname, useRouter } from "next/navigation";
import { api, type CurrentUser } from "./api";

interface CurrentUserState extends CurrentUser {
  loading: boolean;
}

const EMPTY: CurrentUserState = { loading: true, user_id: "", email: "", workspace_id: null, role: null };

const CurrentUserContext = createContext<CurrentUserState & { refresh: () => void }>({
  ...EMPTY,
  refresh: () => {},
});

export function CurrentUserProvider({ children }: { children: React.ReactNode }) {
  const { isLoaded, isSignedIn } = useAuth();
  const [state, setState] = useState<CurrentUserState>(EMPTY);
  const router = useRouter();
  const pathname = usePathname();

  const load = useCallback(() => {
    if (!isSignedIn) {
      setState({ ...EMPTY, loading: false });
      return;
    }
    api
      .getMe()
      .then((me) => setState({ ...me, loading: false }))
      .catch(() => setState({ ...EMPTY, loading: false }));
  }, [isSignedIn]);

  useEffect(() => {
    if (!isLoaded) return;
    // Syncing from Clerk's external auth state (isSignedIn) once it's settled — not
    // derivable state, the same legitimate case as settings/page.tsx's localStorage sync.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load();
  }, [isLoaded, load]);

  // Centralized onboarding gate: any signed-in user with no workspace yet gets sent to
  // /onboarding, from wherever they landed — avoids repeating this check on every page. The
  // reverse also holds: a user who already has a workspace (e.g. followed a stale link, or hit
  // back after finishing onboarding) gets sent to /chat instead of being allowed to submit the
  // onboarding form again, which the backend hard-rejects with 409 "You already belong to a
  // workspace" — one workspace per user is an intentional rule, not a bug, but a signed-in user
  // should never be able to reach a form that can only ever fail.
  useEffect(() => {
    if (!isLoaded || state.loading || !isSignedIn) return;
    if (state.workspace_id === null && pathname !== "/onboarding") {
      router.replace("/onboarding");
    } else if (state.workspace_id !== null && pathname === "/onboarding") {
      router.replace("/chat");
    }
  }, [isLoaded, isSignedIn, state.loading, state.workspace_id, pathname, router]);

  return (
    <CurrentUserContext.Provider value={{ ...state, refresh: load }}>{children}</CurrentUserContext.Provider>
  );
}

export function useCurrentUser() {
  return useContext(CurrentUserContext);
}
