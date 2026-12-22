import { beforeEach, describe, expect, it, vi } from "vitest";

import { deleteAuthCookie, getAccessToken, setAuthCookie } from "./session";

// A fake cookie store in place of Next's cookies(), which only works inside a
// real request. vi.hoisted: vi.mock is moved to the top of the file, so the
// store must exist before it.
const cookieStore = vi.hoisted(() => ({
  get: vi.fn(),
  set: vi.fn(),
  delete: vi.fn(),
}));

vi.mock("next/headers", () => ({
  cookies: async () => cookieStore,
}));

beforeEach(() => {
  cookieStore.get.mockReset();
  cookieStore.set.mockReset();
  cookieStore.delete.mockReset();
  // Don't let the developer's own environment change the results
  vi.stubEnv("COOKIE_SECURE", undefined);
});

/** A response from the API with the given Set-Cookie headers. */
function apiResponse(...setCookies: string[]): Response {
  return new Response(null, {
    headers: setCookies.map((cookie): [string, string] => ["Set-Cookie", cookie]),
  });
}

/** The header FastAPI (Starlette) sends after a successful login. */
const LOGIN_COOKIE = "access_token=abc.def.ghi; HttpOnly; Max-Age=1800; Path=/; SameSite=lax; Secure";

const ATTRIBUTES = { httpOnly: true, secure: true, sameSite: "lax", path: "/" };

describe("getAccessToken", () => {
  it("returns the access_token cookie's value", async () => {
    cookieStore.get.mockReturnValue({ name: "access_token", value: "abc.def.ghi" });

    await expect(getAccessToken()).resolves.toBe("abc.def.ghi");
    expect(cookieStore.get).toHaveBeenCalledWith("access_token");
  });

  it("returns undefined when the browser sent no such cookie", async () => {
    cookieStore.get.mockReturnValue(undefined);

    await expect(getAccessToken()).resolves.toBeUndefined();
  });
});

describe("setAuthCookie", () => {
  it("copies the token and its lifetime from the API's Set-Cookie header", async () => {
    await setAuthCookie(apiResponse(LOGIN_COOKIE));

    expect(cookieStore.set).toHaveBeenCalledExactlyOnceWith("access_token", "abc.def.ghi", {
      ...ATTRIBUTES,
      maxAge: 1800,
    });
  });

  it("finds access_token among several cookies", async () => {
    await setAuthCookie(
      apiResponse("access_token_old=stale; Path=/", "theme=dark; Path=/", LOGIN_COOKIE),
    );

    expect(cookieStore.set).toHaveBeenCalledWith("access_token", "abc.def.ghi", expect.anything());
  });

  it("removes quotes around the value", async () => {
    await setAuthCookie(apiResponse('access_token="abc.def.ghi"; Max-Age=60; Path=/'));

    expect(cookieStore.set).toHaveBeenCalledWith(
      "access_token",
      "abc.def.ghi",
      expect.objectContaining({ maxAge: 60 }),
    );
  });

  it("reads Max-Age in any letter case", async () => {
    await setAuthCookie(apiResponse("access_token=abc; max-age=600; Path=/"));

    expect(cookieStore.set).toHaveBeenCalledWith(
      "access_token",
      "abc",
      expect.objectContaining({ maxAge: 600 }),
    );
  });

  it("sets no maxAge when the API sent none (a browser-session cookie)", async () => {
    await setAuthCookie(apiResponse("access_token=abc; Path=/"));

    const [, , options] = cookieStore.set.mock.calls[0];
    expect(options.maxAge).toBeUndefined();
  });

  it.each([
    ["no Set-Cookie header", apiResponse()],
    ["only other cookies", apiResponse("theme=dark; Path=/")],
    ["an empty access_token", apiResponse("access_token=; Path=/")],
  ])("throws for a response with %s, and sets nothing", async (_case, response) => {
    await expect(setAuthCookie(response)).rejects.toThrow("API response has no access_token cookie");
    expect(cookieStore.set).not.toHaveBeenCalled();
  });
});

describe("deleteAuthCookie", () => {
  it("deletes the cookie with the attributes it was set with", async () => {
    await deleteAuthCookie();

    expect(cookieStore.delete).toHaveBeenCalledExactlyOnceWith({
      name: "access_token",
      ...ATTRIBUTES,
    });
  });
});

describe("COOKIE_SECURE", () => {
  it.each([
    [undefined, true],
    ["", true],
    ["true", true],
    ["1", true],
    ["yes", true],
    ["on", true],
    ["false", false],
    ["0", false],
    ["no", false],
    ["off", false],
    [" False ", false],
  ])("%j sets secure to %s", async (value, secure) => {
    vi.stubEnv("COOKIE_SECURE", value);

    await setAuthCookie(apiResponse(LOGIN_COOKIE));
    await deleteAuthCookie();

    expect(cookieStore.set).toHaveBeenCalledWith(
      "access_token",
      "abc.def.ghi",
      expect.objectContaining({ secure }),
    );
    expect(cookieStore.delete).toHaveBeenCalledWith(expect.objectContaining({ secure }));
  });

  it("rejects an unknown value instead of guessing", async () => {
    vi.stubEnv("COOKIE_SECURE", "maybe");

    await expect(setAuthCookie(apiResponse(LOGIN_COOKIE))).rejects.toThrow(
      'COOKIE_SECURE must be true or false, got "maybe"',
    );
    expect(cookieStore.set).not.toHaveBeenCalled();
  });
});
