import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CardTile } from "@/components/cards/card-tile";
import { LogoutButton } from "@/components/logout-button";
import { getCards } from "@/lib/cards";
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

      <main className="mx-auto max-w-4xl px-4 py-8">
        <h1 className="text-2xl font-semibold tracking-tight">Your cards</h1>
        {/* Reads the session cookie, so it must sit behind a Suspense boundary */}
        <Suspense fallback={<p className="mt-2 text-muted-foreground">Loading your cards…</p>}>
          <CardList />
        </Suspense>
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

async function CardList() {
  const cards = await getCards();

  if (cards.length === 0) {
    return (
      <p className="mt-2 text-muted-foreground">
        Nothing here yet. Generating cards is coming soon.
      </p>
    );
  }

  return (
    <ul className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {cards.map((card) => (
        <li key={card.id} className="grid">
          <CardTile card={card} />
        </li>
      ))}
    </ul>
  );
}
