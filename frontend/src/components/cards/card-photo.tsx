"use client";
// A card's photo, or our placeholder if there is none or it fails to load.
// Client-side because only the browser knows whether the photo loaded.
import Image from "next/image";
import { useState } from "react";

import type { CardImage } from "@/lib/types/card";

const PLACEHOLDER = "/card-placeholder.svg";

/** Fills its parent, which must have a size and `position: relative`. */
export function CardPhoto({ image }: { image: CardImage | undefined }) {
  const [failed, setFailed] = useState(false);

  if (!image || failed) {
    // Empty alt: the placeholder says nothing about the card
    return <Image src={PLACEHOLDER} alt="" fill unoptimized className="object-cover" />;
  }

  return (
    // unoptimized: the browser loads the photo straight from its website
    <Image
      src={image.url}
      alt={image.alt}
      fill
      unoptimized
      className="object-cover"
      onError={() => setFailed(true)}
    />
  );
}
