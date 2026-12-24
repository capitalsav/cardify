// Card shapes returned by the FastAPI backend (backend module: app/schemas/card.py).

/** A fact's value. `type` says which of the four shapes it is. */
export type FactValue =
  | { type: "text"; text: string }
  | { type: "number"; number: number; unit: string | null }
  // At least one of min and max is set
  | { type: "range"; min: number | null; max: number | null; unit: string | null }
  | { type: "list"; items: string[] };

export type Fact = {
  /** Free text, e.g. "Weight" */
  label: string;
  value: FactValue;
};

export type CardImage = {
  url: string;
  alt: string;
  author: string | null;
  license: string | null;
  license_url: string | null;
  source_url: string | null;
};

export type CardSection = {
  title: string;
  text: string;
};

export type CardContent = {
  schema_version: 1;
  summary: string;
  category: string[];
  /** The first image is the primary one */
  images: CardImage[];
  facts: Fact[];
  sections: CardSection[];
};

/** A card as returned by the API (backend schema `CardRead`). */
export type Card = {
  id: number;
  /** What the user typed */
  query: string;
  status: "pending" | "ready" | "failed";
  /** Set only when the status is "failed" */
  error_code: string | null;
  /** title and content are null until the card is ready */
  title: string | null;
  content: CardContent | null;
  /** ISO 8601 timestamp string */
  created_at: string;
};
