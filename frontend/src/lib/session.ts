// The browser's copy of the access token, kept in an httpOnly cookie.
//
// FastAPI sets the cookie on its response to the Next.js server, not to the
// browser, so after login the token is copied from that response into our own
// response with the same attributes. Server-only: uses cookies() from next/headers.
import "server-only";

import { cookies } from "next/headers";

import { ACCESS_TOKEN_COOKIE } from "@/lib/api";

/**
 * Cookie attributes. They match the backend's (app/routers/auth.py), so the
 * cookie behaves the same whichever side set it.
 */
function cookieAttributes() {
  return {
    httpOnly: true, // JavaScript can't read it, so XSS can't steal it
    secure: cookieSecure(), // HTTPS only (browsers also allow http://localhost)
    sameSite: "lax", // not sent on cross-site POSTs, which blocks CSRF
    path: "/",
  } as const;
}

/** The browser's access token, or undefined if it has none. */
export async function getAccessToken(): Promise<string | undefined> {
  return (await cookies()).get(ACCESS_TOKEN_COOKIE)?.value;
}

/**
 * Copy the access token from an API response (POST /auth/login) to the browser.
 *
 * Only works in a Server Action or Route Handler: cookies can't be set while
 * a page is rendering.
 */
export async function setAuthCookie(apiResponse: Response): Promise<void> {
  const { token, maxAge } = readAccessTokenCookie(apiResponse);
  (await cookies()).set(ACCESS_TOKEN_COOKIE, token, { ...cookieAttributes(), maxAge });
}

/**
 * Tell the browser to delete the access token cookie (logout).
 *
 * Only works in a Server Action or Route Handler. The token itself stays valid
 * until it expires: the backend doesn't revoke tokens.
 */
export async function deleteAuthCookie(): Promise<void> {
  (await cookies()).delete({ name: ACCESS_TOKEN_COOKIE, ...cookieAttributes() });
}

/**
 * Find the access_token cookie in the API response's Set-Cookie headers.
 *
 * Example header:
 *   access_token=eyJhbGc...; HttpOnly; Max-Age=1800; Path=/; SameSite=lax; Secure
 */
function readAccessTokenCookie(apiResponse: Response): { token: string; maxAge?: number } {
  const prefix = `${ACCESS_TOKEN_COOKIE}=`;
  const header = apiResponse.headers.getSetCookie().find((cookie) => cookie.startsWith(prefix));

  const [nameValue, ...attributes] = header?.split(";") ?? [];
  // Remove quotes in case the value was sent as a quoted string
  const token = nameValue?.slice(prefix.length).trim().replace(/^"(.*)"$/, "$1");
  if (!token) {
    throw new Error(`API response has no ${ACCESS_TOKEN_COOKIE} cookie`);
  }

  // Keep the API's lifetime (ACCESS_TOKEN_EXPIRE_MINUTES), so the cookie
  // expires together with the token inside it
  const maxAgeAttribute = attributes
    .map((attribute) => attribute.trim().match(/^max-age=(\d+)$/i))
    .find((match) => match !== null);
  const maxAge = maxAgeAttribute ? Number(maxAgeAttribute[1]) : undefined;

  return { token, maxAge };
}

/**
 * COOKIE_SECURE from the environment, read like the backend reads it
 * (pydantic bool): unset means true; "false", "0", "no", "off" mean false.
 */
function cookieSecure(): boolean {
  const value = process.env.COOKIE_SECURE?.trim().toLowerCase();
  if (value === undefined || value === "") {
    return true;
  }
  if (["1", "true", "t", "yes", "y", "on"].includes(value)) {
    return true;
  }
  if (["0", "false", "f", "no", "n", "off"].includes(value)) {
    return false;
  }
  throw new Error(`COOKIE_SECURE must be true or false, got "${process.env.COOKIE_SECURE}"`);
}
