// Data Access Layer: the one place that decides who the current user is.
//
// The browser's token is only trusted after FastAPI accepts it (GET /auth/me),
// since only the backend can verify the token's signature and that the user
// still exists and is active. Server-only.
import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { getAccessToken } from "@/lib/session";
import type { User } from "@/lib/types/user";

/**
 * The logged-in user, or null if there is none (no cookie, or the API rejects
 * the token: expired, tampered, user deleted or inactive).
 *
 * Wrapped in React's cache: all calls while rendering one request share one
 * API call. Each new request checks again. In Server Actions the wrapper does
 * nothing, so every call there asks the API.
 *
 * Reads cookies, so with Cache Components a component that calls this must
 * sit inside a <Suspense> boundary.
 */
export const getCurrentUser = cache(async (): Promise<User | null> => {
  const accessToken = await getAccessToken();
  if (!accessToken) {
    // No cookie: not logged in, no need to ask the API
    return null;
  }

  try {
    const response = await apiFetch("/auth/me", { accessToken });
    return (await response.json()) as User;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return null;
    }
    // API down, timeout, 5xx: an error page, not "logged out"
    throw error;
  }
});

/**
 * The logged-in user; redirects to /login if there is none.
 * Use in pages, components and Server Actions that require login.
 */
export async function requireUser(): Promise<User> {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }
  return user;
}
