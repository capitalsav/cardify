// Calls to the FastAPI backend. Server-only: the browser never talks to the
// API directly (it can't reach API_URL, e.g. http://api:8000 in Docker).
import "server-only";

/** Name of the httpOnly cookie that carries the access token (backend: app/security.py). */
export const ACCESS_TOKEN_COOKIE = "access_token";

/** Give up on an API request after this long, so a hung API can't hang the page. */
const REQUEST_TIMEOUT_MS = 10_000;

/** The API answered with a non-2xx status. */
export class ApiError extends Error {
  readonly status: number;
  /**
   * FastAPI's `detail`: a string for our own errors (e.g. "Email already
   * registered"), a list of field errors for 422, or null if the body had none.
   */
  readonly detail: unknown;

  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `API request failed with status ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

type ApiFetchOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  /** Request body, sent as JSON. */
  json?: unknown;
  /** The browser's access token, forwarded to the API as the access_token cookie. */
  accessToken?: string;
};

/**
 * Call the API and return the response if its status is 2xx.
 *
 * Throws ApiError for any other status. Network failures and timeouts throw
 * the underlying fetch error (TypeError / TimeoutError): callers treat those
 * as "something went wrong".
 *
 * Returns the raw Response so callers can read both the JSON body and
 * headers such as Set-Cookie.
 */
export async function apiFetch(path: string, options: ApiFetchOptions = {}): Promise<Response> {
  const { method = "GET", json, accessToken } = options;

  const headers = new Headers({ Accept: "application/json" });
  if (json !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Cookie", `${ACCESS_TOKEN_COOKIE}=${accessToken}`);
  }

  const response = await fetch(`${apiBaseUrl()}${path}`, {
    method,
    headers,
    body: json === undefined ? undefined : JSON.stringify(json),
    // Auth responses are per user and must never be cached
    cache: "no-store",
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  });

  if (!response.ok) {
    throw new ApiError(response.status, await readDetail(response));
  }
  return response;
}

/** The API base URL, read at request time so the Docker image works with any API_URL. */
function apiBaseUrl(): string {
  const url = process.env.API_URL;
  if (!url) {
    throw new Error("API_URL is not set (e.g. http://localhost:8000 for local development)");
  }
  return url.replace(/\/+$/, "");
}

/** FastAPI error bodies look like {"detail": ...}; anything else gives the whole body or null. */
async function readDetail(response: Response): Promise<unknown> {
  try {
    const body: unknown = await response.json();
    if (body !== null && typeof body === "object" && "detail" in body) {
      return body.detail;
    }
    return body;
  } catch {
    // Empty or non-JSON body, e.g. an error page from a proxy
    return null;
  }
}
