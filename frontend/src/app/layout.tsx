import { ClerkProvider } from "@clerk/nextjs";
import type { Metadata } from "next";
import { Inter, Geist_Mono } from "next/font/google";
import { TooltipProvider } from "@/components/ui/tooltip";
import { clerkAppearance } from "@/lib/clerk-appearance";
import { AuthTokenBridge } from "@/components/auth-token-bridge";
import { CurrentUserProvider } from "@/lib/current-user-context";
import "./globals.css";

const inter = Inter({
  variable: "--font-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "TrendPulse",
  description: "Instagram trend intelligence for brand managers.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`dark ${inter.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-background text-foreground">
        <ClerkProvider appearance={clerkAppearance}>
          <AuthTokenBridge />
          <CurrentUserProvider>
            <TooltipProvider delay={200}>{children}</TooltipProvider>
          </CurrentUserProvider>
        </ClerkProvider>
      </body>
    </html>
  );
}