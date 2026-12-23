// Proxy (formerly Middleware): runs before every request that `config.matcher`
// matches, before any page renders.
//
// It can only do an optimistic check: is there an access_token cookie at all?
// Whether the token is valid is only known after FastAPI's /auth/me, which the
// pages do themselves (requireUser in the DAL). So the rules are:
// - protected page and no cookie: redirect to /login right away
// - anything else: let the request through, the page decides
//
// It must never redirect away from /login or /register because of a cookie:
// an expired cookie would bounce the user between /login and /dashboard forever.
import { NextResponse, type NextRequest } from "next/server";

// Same value as ACCESS_TOKEN_COOKIE in lib/api.ts (that module is server-only,
// which Proxy can't import); proxy.test.ts checks that they match.
export const ACCESS_TOKEN_COOKIE = "access_token";

export function proxy(request: NextRequest) {
  // Only page loads and prefetches. Server Actions are POSTs to the page they
  // are used on (e.g. logout on /dashboard); they check the user themselves.
  if (request.method !== "GET" && request.method !== "HEAD") {
    return NextResponse.next();
  }

  if (!request.cookies.get(ACCESS_TOKEN_COOKIE)?.value) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  return NextResponse.next();
}

export const config = {
  // Protected pages: /dashboard and everything below it.
  // Must be a constant (Next reads it at build time).
  matcher: ["/dashboard/:path*"],
};
