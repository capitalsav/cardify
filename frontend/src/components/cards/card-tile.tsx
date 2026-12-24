// One card on the dashboard: photo, title and one category. The whole tile
// links to the card's page, which shows everything else.
import Link from "next/link";

import { CardPhoto } from "@/components/cards/card-photo";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Card as CardData } from "@/lib/types/card";

export function CardTile({ card }: { card: CardData }) {
  // No title yet while the card is being generated: show what the user typed
  const name = card.title ?? card.query;

  return (
    <Link
      href={`/dashboard/cards/${card.id}`}
      className="rounded-xl outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <Card className="h-full pt-0 transition-shadow hover:shadow-md">
        <div className="relative aspect-4/3 bg-muted">
          <CardPhoto image={card.content?.images[0]} />
        </div>
        <CardHeader>
          <CardTitle>
            <h2>{name}</h2>
          </CardTitle>
          <CardDescription>{describe(card)}</CardDescription>
        </CardHeader>
      </Card>
    </Link>
  );
}

/** The small line under the title. */
function describe(card: CardData): string | undefined {
  switch (card.status) {
    case "pending":
      return "Generating…";
    case "failed":
      return "Failed";
    case "ready":
      // The last category is the most specific: "Dog breed", not "Animal"
      return card.content?.category.at(-1);
  }
}
