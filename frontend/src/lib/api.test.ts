import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiFetch } from "./api";

// A fake fetch: each test decides what the "API" answers, and can inspect
// what apiFetch sent. Replaced before every test; vitest.config.mts
// (unstubGlobals, unstubEnvs) restores the real fetch and env afterwards.
const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_URL", "http://api.test");
});

/** A JSON response, like FastAPI sends. */
function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** The URL and options of the (only) request apiFetch made. */
function sentRequest(): { url: string; init: RequestInit; headers: Headers } {
  expect(fetchMock).toHaveBeenCalledTimes(1);
  const [url, init = {}] = fetchMock.mock.calls[0];
  return { url: String(url), init, headers: new Headers(init.headers) };
}

/** Run apiFetch and return the error it throws (fails the test if it doesn't throw). */
async function apiFetchError(...args: Parameters<typeof apiFetch>): Promise<unknown> {
  try {
    await apiFetch(...args);
  } catch (error) {
    return error;
  }
  throw new Error("expected apiFetch to throw");
}

describe("apiFetch request", () => {
  it("sends a GET to API_URL + path by default", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ ok: true }));

    await apiFetch("/auth/me");

    const { url, init, headers } = sentRequest();
    expect(url).toBe("http://api.test/auth/me");
    expect(init.method).toBe("GET");
    expect(init.body).toBeUndefined();
    expect(headers.get("Accept")).toBe("application/json");
    expect(headers.has("Content-Type")).toBe(false);
  });

  it("ignores trailing slashes in API_URL", async () => {
    vi.stubEnv("API_URL", "http://api.test//");
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiFetch("/health");

    expect(sentRequest().url).toBe("http://api.test/health");
  });

  it("sends the json option as a JSON body", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}, 201));
    const body = { email: "anna@example.com", password: "correct horse" };

    await apiFetch("/auth/register", { method: "POST", json: body });

    const { init, headers } = sentRequest();
    expect(init.method).toBe("POST");
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(JSON.parse(String(init.body))).toEqual(body);
  });

  it("forwards the access token as the access_token cookie", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiFetch("/auth/me", { accessToken: "header.payload.signature" });

    expect(sentRequest().headers.get("Cookie")).toBe("access_token=header.payload.signature");
  });

  it("sends no cookie without an access token", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiFetch("/auth/me");

    expect(sentRequest().headers.has("Cookie")).toBe(false);
  });

  it("never caches and sets a timeout", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));

    await apiFetch("/auth/me");

    const { init } = sentRequest();
    expect(init.cache).toBe("no-store");
    expect(init.signal).toBeInstanceOf(AbortSignal);
  });

  it.each([undefined, ""])("throws a clear error when API_URL is %j", async (value) => {
    vi.stubEnv("API_URL", value);

    await expect(apiFetch("/auth/me")).rejects.toThrow("API_URL is not set");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("apiFetch response", () => {
  it("returns the response itself for a 2xx status, so callers can read body and headers", async () => {
    const response = jsonResponse({ id: 1 }, 201);
    fetchMock.mockResolvedValue(response);

    await expect(apiFetch("/auth/register", { method: "POST" })).resolves.toBe(response);
  });

  it("throws ApiError with FastAPI's detail string", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: "Email already registered" }, 409));

    const error = await apiFetchError("/auth/register", { method: "POST" });

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      detail: "Email already registered",
      message: "Email already registered",
    });
  });

  it("keeps a 422 detail list as it is, with a generic message", async () => {
    const detail = [{ loc: ["body", "email"], msg: "value is not a valid email address" }];
    fetchMock.mockResolvedValue(jsonResponse({ detail }, 422));

    const error = await apiFetchError("/auth/register", { method: "POST" });

    expect(error).toMatchObject({
      status: 422,
      detail,
      message: "API request failed with status 422",
    });
  });

  it("uses the whole body as detail when it has no detail field", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ error: "teapot" }, 418));

    const error = await apiFetchError("/auth/me");

    expect(error).toMatchObject({ status: 418, detail: { error: "teapot" } });
  });

  it.each([
    ["a non-JSON body", "<html>Bad Gateway</html>"],
    ["an empty body", null],
  ])("sets detail to null for %s", async (_case, body) => {
    fetchMock.mockResolvedValue(new Response(body, { status: 502 }));

    const error = await apiFetchError("/auth/me");

    expect(error).toMatchObject({
      status: 502,
      detail: null,
      message: "API request failed with status 502",
    });
  });

  it("passes network errors through unchanged, not as ApiError", async () => {
    const networkError = new TypeError("fetch failed");
    fetchMock.mockRejectedValue(networkError);

    await expect(apiFetch("/auth/me")).rejects.toBe(networkError);
  });
});
