import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { CardMessage } from "@/components/cards/card-message";
import { CardView } from "@/components/cards/card-view";
import { getCard } from "@/lib/cards";

export const metadata: Metadata = {
  title: "Card · Cardify",
};

type CardPageProps = { params: Promise<{ id: string }> };

export default function CardPage({ params }: CardPageProps) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-6xl flex-col gap-3 p-3 sm:p-6">
      <Link href="/dashboard" className="self-start text-sm text-muted-foreground hover:underline">
        ← Your cards
      </Link>
      {/* The id and the session cookie are only known per request, hence Suspense */}
      <Suspense fallback={<CardMessage>Loading…</CardMessage>}>
        <CardDetails params={params} />
      </Suspense>
    </main>
  );
}

async function CardDetails({ params }: CardPageProps) {
  const { id } = await params;
  const card = await getCard(id);

  if (!card) {
    notFound();
  }
  if (card.status === "failed") {
    return <CardMessage>We couldn&apos;t create a card for “{card.query}”.</CardMessage>;
  }
  if (card.status === "pending" || !card.content) {
    return <CardMessage>Generating a card for “{card.query}”…</CardMessage>;
  }
  return <CardView title={card.title ?? card.query} content={card.content} />;
}
