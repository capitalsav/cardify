// Reading cards from the API. Server-only.
//
// These functions read cookies, so with Cache Components a component that
// calls them must sit inside a <Suspense> boundary.
import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { Card } from "@/lib/types/card";

/** The logged-in user's cards, newest first. Redirects to /login without a valid session. */
export const getCards = cache(async (): Promise<Card[]> => {
  const response = await fetchLoggedIn("/cards");
  return (await response.json()) as Card[];
});

/**
 * One of the logged-in user's cards, or null if they have no card with this id.
 * `id` comes from the page URL, so it can be any text.
 */
export const getCard = cache(async (id: string): Promise<Card | null> => {
  // Only digits may become part of the API path
  if (!/^\d+$/.test(id)) {
    return null;
  }

  try {
    const response = await fetchLoggedIn(`/cards/${id}`);
    return (await response.json()) as Card;
  } catch (error) {
    // 404: no such card, or someone else's. 422: the number is out of range
    if (error instanceof ApiError && (error.status === 404 || error.status === 422)) {
      return null;
    }
    throw error;
  }
});

/** GET an API path as the logged-in user; redirects to /login if the API answers 401. */
async function fetchLoggedIn(path: string): Promise<Response> {
  const accessToken = await getAccessToken();
  if (!accessToken) {
    redirect("/login");
  }

  try {
    return await apiFetch(path, { accessToken });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      redirect("/login");
    }
    throw error;
  }
}
