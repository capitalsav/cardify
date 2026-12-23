import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { LogoutButton } from "@/components/logout-button";
import { requireUser } from "@/lib/dal";

export const metadata: Metadata = {
  title: "Dashboard · Cardify",
};

export default function DashboardPage() {
  return (
    <div className="min-h-screen">
      <header className="border-b">
        <div className="mx-auto flex h-14 max-w-4xl items-center justify-between px-4">
          <Link href="/dashboard" className="font-semibold tracking-tight">
            Cardify
          </Link>
          {/* Reads the session cookie, so it must sit behind a Suspense boundary */}
          <Suspense fallback={<div className="h-7 w-60 animate-pulse rounded bg-muted" />}>
            <CurrentUser />
          </Suspense>
        </div>
      </header>

      {/* Static: no user data here, so it prerenders and shows instantly */}
      <main className="mx-auto max-w-4xl px-4 py-8">
        <h1 className="text-2xl font-semibold tracking-tight">Your flashcards</h1>
        <p className="mt-2 text-muted-foreground">
          Nothing here yet. Generating cards from text is coming soon.
        </p>
      </main>
    </div>
  );
}

// Protects the page: without a valid session, requireUser() redirects to /login
async function CurrentUser() {
  const user = await requireUser();
  return (
    <div className="flex items-center gap-3">
      <span className="text-sm text-muted-foreground">{user.email}</span>
      <LogoutButton />
    </div>
  );
}
