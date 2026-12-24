// Turns a fact's value into the text shown on the card.
import type { FactValue } from "@/lib/types/card";

// min2: commas only from 10,000 up, so a year stays "1963", not "1,963".
// By default, only 3 decimals are kept and 0.0005 would become "0.001".
const numberFormat = new Intl.NumberFormat("en-US", {
  useGrouping: "min2",
  maximumFractionDigits: 20,
});

/** For example "Germany", "13 years", "up to 5 kg" or "Red, Cream". */
export function formatFactValue(value: FactValue): string {
  switch (value.type) {
    case "text":
      return value.text;
    case "number":
      return withUnit(numberFormat.format(value.number), value.unit);
    case "range":
      return withUnit(formatRange(value.min, value.max), value.unit);
    case "list":
      return value.items.join(", ");
  }
}

function formatRange(min: number | null, max: number | null): string {
  if (min !== null && max !== null) {
    if (min === max) {
      return numberFormat.format(min);
    }
    // "-10 to 5" is easier to read than "-10–5"
    const separator = min < 0 ? " to " : "–";
    return `${numberFormat.format(min)}${separator}${numberFormat.format(max)}`;
  }
  if (min !== null) {
    return `from ${numberFormat.format(min)}`;
  }
  // The backend rejects a range with neither end
  return max !== null ? `up to ${numberFormat.format(max)}` : "";
}

function withUnit(text: string, unit: string | null): string {
  if (unit === null) {
    return text;
  }
  return unit === "%" ? `${text}%` : `${text} ${unit}`;
}
