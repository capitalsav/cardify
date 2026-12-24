// The full card, styled like one physical card that fills the page.
// Phones: one column. From tablets up: photos and facts left, text right.
import type { ReactNode } from "react";

import { CardPhoto } from "@/components/cards/card-photo";
import { formatFactValue } from "@/lib/format-fact";
import type { CardContent, CardImage, Fact } from "@/lib/types/card";

export function CardView({ title, content }: { title: string; content: CardContent }) {
  const [mainImage, ...otherImages] = content.images;

  // On phones the two column wrappers are "contents": the browser ignores them,
  // so order-1 to order-4 can put the photo first and the facts before the sections.
  return (
    <article className="flex grow flex-col gap-6 rounded-3xl border border-foreground/80 bg-card p-4 text-card-foreground sm:p-6 md:flex-row md:gap-8 md:p-8">
      <div className="contents md:block md:w-3/5">
        <header className="order-2">
          <h1 className="text-3xl font-semibold tracking-tight wrap-break-word">{title}</h1>
          {content.category.length > 0 && (
            <p className="mt-1 text-sm text-muted-foreground">{content.category.join(" · ")}</p>
          )}
          <p className="mt-4 text-lg">{content.summary}</p>
        </header>

        <div className="order-4 space-y-6 md:mt-8">
          {content.sections.map((section, index) => (
            <section key={index}>
              <h2 className="text-xl font-semibold tracking-tight">{section.title}</h2>
              {/* pre-line keeps the line breaks between paragraphs */}
              <p className="mt-2 leading-relaxed whitespace-pre-line">{section.text}</p>
            </section>
          ))}
        </div>
      </div>

      <div className="contents md:order-first md:block md:w-2/5">
        <div className="order-1">
          <Photo image={mainImage} />
          {otherImages.length > 0 && (
            <div className="mt-3 grid grid-cols-2 gap-3">
              {otherImages.map((image, index) => (
                <Photo key={index} image={image} />
              ))}
            </div>
          )}
        </div>

        {content.facts.length > 0 && <Facts facts={content.facts} />}
      </div>
    </article>
  );
}

function Facts({ facts }: { facts: Fact[] }) {
  return (
    <dl className="order-3 divide-y border-y text-sm md:mt-6">
      {facts.map((fact, index) => (
        <div key={index} className="flex justify-between gap-4 py-2">
          <dt className="text-muted-foreground">{fact.label}</dt>
          <dd className="text-right font-medium">{formatFactValue(fact.value)}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A photo with its credit, which licenses such as CC BY require us to show. */
function Photo({ image }: { image: CardImage | undefined }) {
  return (
    <figure>
      <div className="relative aspect-4/3 overflow-hidden rounded-2xl bg-muted">
        <CardPhoto image={image} />
      </div>
      {image && (image.author || image.license) && (
        <figcaption className="mt-1.5 text-xs text-muted-foreground">
          Photo:{" "}
          <MaybeLink href={image.source_url}>{image.author ?? "unknown author"}</MaybeLink>
          {image.license && (
            <>
              , <MaybeLink href={image.license_url}>{image.license}</MaybeLink>
            </>
          )}
        </figcaption>
      )}
    </figure>
  );
}

/** A link to another website, or just the text if there is no address. */
function MaybeLink({ href, children }: { href: string | null; children: ReactNode }) {
  if (!href) {
    return children;
  }
  return (
    <a href={href} target="_blank" rel="noreferrer" className="underline underline-offset-2">
      {children}
    </a>
  );
}
