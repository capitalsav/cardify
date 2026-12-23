import Link from "next/link";
import { Suspense } from "react";
import { Brain, FileText, Sparkles, type LucideIcon } from "lucide-react";

import { LogoutButton } from "@/components/logout-button";
import { Button } from "@/components/ui/button";
import { getCurrentUser } from "@/lib/dal";

const FEATURES: { icon: LucideIcon; title: string; text: string }[] = [
  {
    icon: FileText,
    title: "Paste any text",
    text: "Lecture notes, an article, a book chapter: whatever you need to learn.",
  },
  {
    icon: Sparkles,
    title: "Get flashcards",
    text: "Cardify turns it into clear question-and-answer cards for you.",
  },
  {
    icon: Brain,
    title: "Study and remember",
    text: "Review your cards and keep what you learned.",
  },
];

export default function Home() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b">
        <div className="mx-auto flex h-14 w-full max-w-5xl items-center justify-between px-4">
          <Link href="/" className="font-semibold tracking-tight">
            Cardify
          </Link>
          <nav className="flex items-center gap-2">
            {/* Read the session cookie, so they sit behind Suspense. The
                fallback is the logged-out version, what most visitors see. */}
            <Suspense fallback={<LoggedOutLinks size="sm" />}>
              <AuthLinks size="sm" />
            </Suspense>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <section className="mx-auto flex max-w-3xl flex-col items-center gap-6 px-4 py-20 text-center sm:py-28">
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">
            Turn any text into flashcards
          </h1>
          <p className="max-w-xl text-lg text-muted-foreground">
            Paste what you&apos;re studying and Cardify creates flashcards from it,
            so you spend your time learning instead of writing cards.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-3">
            <Suspense fallback={<LoggedOutLinks size="lg" />}>
              <AuthLinks size="lg" />
            </Suspense>
          </div>
        </section>

        <section className="mx-auto grid max-w-5xl gap-4 px-4 pb-20 sm:grid-cols-3">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <div key={title} className="rounded-xl border p-6">
              <Icon className="size-6 text-muted-foreground" aria-hidden />
              <h2 className="mt-4 font-semibold">{title}</h2>
              <p className="mt-1 text-sm text-muted-foreground">{text}</p>
            </div>
          ))}
        </section>
      </main>
    </div>
  );
}

type LinkSize = "sm" | "lg";

// Log in / sign up for logged-out visitors. For logged-in ones: in the hero
// (size "lg") a "Go to dashboard" button; in the header (size "sm") the email,
// so it's clear who is logged in, a Dashboard link and Log out.
async function AuthLinks({ size }: { size: LinkSize }) {
  // The home page must work even when the API is down: treat that as logged out
  const user = await getCurrentUser().catch(() => null);
  if (!user) {
    return <LoggedOutLinks size={size} />;
  }
  if (size === "lg") {
    return (
      <Button asChild size="lg">
        <Link href="/dashboard">Go to dashboard</Link>
      </Button>
    );
  }
  return (
    <>
      {/* Hidden on narrow screens, where it would crowd the header */}
      <span className="hidden text-sm text-muted-foreground sm:inline">{user.email}</span>
      <Button asChild size="sm" variant="ghost">
        <Link href="/dashboard">Dashboard</Link>
      </Button>
      <LogoutButton />
    </>
  );
}

function LoggedOutLinks({ size }: { size: LinkSize }) {
  return (
    <>
      <Button asChild size={size} variant="ghost">
        <Link href="/login">Log in</Link>
      </Button>
      <Button asChild size={size}>
        <Link href="/register">{size === "lg" ? "Get started" : "Sign up"}</Link>
      </Button>
    </>
  );
}
