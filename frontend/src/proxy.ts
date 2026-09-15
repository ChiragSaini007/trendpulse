import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";

// Protected-first: this is an internal tool, not a marketing site — everything requires a
// signed-in session except the landing page and Clerk's own auth pages. /onboarding is
// reachable while signed in even before a workspace exists (see app/onboarding/page.tsx).
const isPublicRoute = createRouteMatcher(["/", "/sign-in(.*)", "/sign-up(.*)"]);

export default clerkMiddleware(async (auth, req) => {
  if (!isPublicRoute(req)) await auth.protect();
});

export const config = {
  matcher: [
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
    "/__clerk/:path*",
  ],
};
