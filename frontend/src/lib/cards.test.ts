import { beforeEach, describe, expect, it, vi } from "vitest";

import { getCard, getCards } from "./cards";
import type { Card } from "./types/card";

// Only the edges are faked: the browser's cookies, Next's redirect() and the
// network (fetch). The real session.ts and api.ts run in between.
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

const CARD: Card = {
  id: 7,
  query: "Dagshund",
  status: "pending",
  error_code: null,
  title: null,
  content: null,
  created_at: "2026-12-24T10:15:00Z",
};

beforeEach(() => {
  cookieStore.get.mockReset();
  cookieStore.get.mockReturnValue({ name: "access_token", value: "abc.def.ghi" });
  redirect.mockClear();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_URL", "http://api.test");
});

function apiAnswers(status: number, body: unknown) {
  fetchMock.mockResolvedValue(new Response(JSON.stringify(body), { status }));
}

// The same login rules apply to both functions
describe.each([
  { name: "getCards", load: () => getCards() },
  { name: "getCard", load: () => getCard("7") },
])("$name without a valid session", ({ load }) => {
  it("redirects to /login without calling the API when there is no cookie", async () => {
    cookieStore.get.mockReturnValue(undefined);

    await expect(load()).rejects.toThrow("NEXT_REDIRECT /login");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("redirects to /login when the API rejects the token", async () => {
    apiAnswers(401, { detail: "Not authenticated" });

    await expect(load()).rejects.toThrow("NEXT_REDIRECT /login");
  });
});

describe("getCards", () => {
  it("asks GET /cards with the browser's token and returns the cards", async () => {
    apiAnswers(200, [CARD]);

    await expect(getCards()).resolves.toEqual([CARD]);

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://api.test/cards");
    expect(new Headers(init?.headers).get("Cookie")).toBe("access_token=abc.def.ghi");
  });

  it("passes on API errors", async () => {
    apiAnswers(500, { detail: "Server error" });

    await expect(getCards()).rejects.toMatchObject({ status: 500 });
    expect(redirect).not.toHaveBeenCalled();
  });
});

describe("getCard", () => {
  it("asks GET /cards/{id} and returns the card", async () => {
    apiAnswers(200, CARD);

    await expect(getCard("7")).resolves.toEqual(CARD);
    expect(fetchMock.mock.calls[0][0]).toBe("http://api.test/cards/7");
  });

  it.each([404, 422])("returns null when the API answers %i", async (status) => {
    apiAnswers(status, { detail: "..." });

    await expect(getCard("7")).resolves.toBeNull();
  });

  it.each(["", "abc", "-1", "1.5", "7/..", "../auth/me", "7?x=1"])(
    "returns null for the id %j without calling the API",
    async (id) => {
      await expect(getCard(id)).resolves.toBeNull();
      expect(fetchMock).not.toHaveBeenCalled();
    },
  );

  it("passes on other API errors", async () => {
    apiAnswers(500, { detail: "Server error" });

    await expect(getCard("7")).rejects.toMatchObject({ status: 500 });
  });
});
