// An empty card with a short message, shown when there is no content to display.
import type { ReactNode } from "react";

export function CardMessage({ children }: { children: ReactNode }) {
  return (
    <div className="flex grow items-center justify-center rounded-3xl border border-foreground/80 bg-card p-8 text-center text-muted-foreground">
      <p>{children}</p>
    </div>
  );
}
