import { NextRequest } from "next/server";
import {
  getRedirectUrl,
  unstable_doesMiddlewareMatch,
} from "next/experimental/testing/server";
import { describe, expect, it } from "vitest";

import { ACCESS_TOKEN_COOKIE as API_COOKIE_NAME } from "@/lib/api";
import { ACCESS_TOKEN_COOKIE, config, proxy } from "./proxy";

const ORIGIN = "http://localhost:3000";

/** A request as the browser sends it, optionally with the token cookie. */
function request(path: string, { cookie, method = "GET" }: { cookie?: string; method?: string } = {}) {
  return new NextRequest(`${ORIGIN}${path}`, {
    method,
    headers: cookie === undefined ? {} : { Cookie: `access_token=${cookie}` },
  });
}

/** NextResponse.next() marks the response with this header: "go on to the page". */
function passesThrough(response: Response) {
  return response.headers.get("x-middleware-next") === "1";
}

describe("proxy", () => {
  it.each(["/dashboard", "/dashboard/cards/42"])(
    "redirects %s to /login without a cookie",
    (path) => {
      const response = proxy(request(path));

      expect(response.status).toBe(307);
      expect(getRedirectUrl(response)).toBe(`${ORIGIN}/login`);
    },
  );

  it("redirects when the cookie is empty", () => {
    const response = proxy(request("/dashboard", { cookie: "" }));

    expect(getRedirectUrl(response)).toBe(`${ORIGIN}/login`);
  });

  it("lets the request through when there is a cookie, without checking it", () => {
    // Even a garbage token passes: only the page (via /auth/me) can tell
    // whether it's valid, and it redirects to /login itself if not.
    const response = proxy(request("/dashboard", { cookie: "garbage" }));

    expect(getRedirectUrl(response)).toBeNull();
    expect(passesThrough(response)).toBe(true);
  });

  it("redirects HEAD requests without a cookie, like GET", () => {
    const response = proxy(request("/dashboard", { method: "HEAD" }));

    expect(getRedirectUrl(response)).toBe(`${ORIGIN}/login`);
  });

  it("lets Server Action POSTs through without a cookie: actions check the user themselves", () => {
    const response = proxy(request("/dashboard", { method: "POST" }));

    expect(getRedirectUrl(response)).toBeNull();
    expect(passesThrough(response)).toBe(true);
  });

  it("uses the same cookie name as the rest of the app", () => {
    expect(ACCESS_TOKEN_COOKIE).toBe(API_COOKIE_NAME);
  });
});

describe("proxy matcher", () => {
  it.each(["/dashboard", "/dashboard/", "/dashboard/cards", "/dashboard/cards/42"])(
    "runs on %s",
    (url) => {
      expect(unstable_doesMiddlewareMatch({ config, url })).toBe(true);
    },
  );

  // Never on the auth pages (that could loop), public pages or static files
  it.each(["/", "/login", "/register", "/dashboards", "/favicon.ico", "/_next/static/chunk.js"])(
    "does not run on %s",
    (url) => {
      expect(unstable_doesMiddlewareMatch({ config, url })).toBe(false);
    },
  );
});
