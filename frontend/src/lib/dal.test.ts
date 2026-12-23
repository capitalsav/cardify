import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "./api";
import { getCurrentUser, requireUser } from "./dal";
import type { User } from "./types/user";

// Only the edges are faked: the browser's cookies, Next's redirect() and the
// network (fetch). The real session.ts and api.ts run in between, so these
// tests also check that the pieces fit together.
const cookieStore = vi.hoisted(() => ({ get: vi.fn() }));

vi.mock("next/headers", () => ({
  cookies: async () => cookieStore,
}));

// Like the real redirect(), this throws, so the calling code stops there
const redirect = vi.hoisted(() =>
  vi.fn((url: string): never => {
    throw new Error(`NEXT_REDIRECT ${url}`);
  }),
);

vi.mock("next/navigation", () => ({ redirect }));

const fetchMock = vi.fn<typeof fetch>();

const USER: User = {
  id: 1,
  email: "anna@example.com",
  is_active: true,
  created_at: "2026-12-22T10:15:00Z",
};

beforeEach(() => {
  cookieStore.get.mockReset();
  redirect.mockClear();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_URL", "http://api.test");
});

function loggedInBrowser(token = "abc.def.ghi") {
  cookieStore.get.mockReturnValue({ name: "access_token", value: token });
}

function loggedOutBrowser() {
  cookieStore.get.mockReturnValue(undefined);
}

function apiAnswers(status: number, body: unknown) {
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
}

// Note: React's cache() only deduplicates while React renders on the server.
// Here it calls the function every time, so each test gets a fresh result.

describe("getCurrentUser", () => {
  it("returns null without calling the API when there is no cookie", async () => {
    loggedOutBrowser();

    await expect(getCurrentUser()).resolves.toBeNull();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("asks GET /auth/me with the browser's token and returns the user", async () => {
    loggedInBrowser("abc.def.ghi");
    apiAnswers(200, USER);

    await expect(getCurrentUser()).resolves.toEqual(USER);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toBe("http://api.test/auth/me");
    expect(init?.method).toBe("GET");
    expect(new Headers(init?.headers).get("Cookie")).toBe("access_token=abc.def.ghi");
  });

  it("returns null when the API rejects the token (401)", async () => {
    loggedInBrowser("expired.or.tampered");
    apiAnswers(401, { detail: "Not authenticated" });

    await expect(getCurrentUser()).resolves.toBeNull();
  });

  it("throws on other API errors instead of treating them as logged out", async () => {
    loggedInBrowser();
    apiAnswers(500, { detail: "Internal Server Error" });

    const error = await getCurrentUser().catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 500 });
  });

  it("throws when the API can't be reached", async () => {
    loggedInBrowser();
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));

    await expect(getCurrentUser()).rejects.toThrow("fetch failed");
  });
});

describe("requireUser", () => {
  it("returns the logged-in user without redirecting", async () => {
    loggedInBrowser();
    apiAnswers(200, USER);

    await expect(requireUser()).resolves.toEqual(USER);
    expect(redirect).not.toHaveBeenCalled();
  });

  it("redirects to /login when there is no cookie", async () => {
    loggedOutBrowser();

    await expect(requireUser()).rejects.toThrow("NEXT_REDIRECT /login");
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/login");
  });

  it("redirects to /login when the API rejects the token", async () => {
    loggedInBrowser();
    apiAnswers(401, { detail: "Not authenticated" });

    await expect(requireUser()).rejects.toThrow("NEXT_REDIRECT /login");
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/login");
  });

  it("does not redirect when the API fails: the error reaches the error page", async () => {
    loggedInBrowser();
    apiAnswers(503, { detail: "Service Unavailable" });

    await expect(requireUser()).rejects.toBeInstanceOf(ApiError);
    expect(redirect).not.toHaveBeenCalled();
  });
});
