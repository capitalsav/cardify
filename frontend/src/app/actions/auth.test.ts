import { beforeEach, describe, expect, it, vi } from "vitest";

import { login, logout, register } from "./auth";

// As in dal.test.ts, only the edges are faked: cookies(), redirect() and the
// network. The real validation, api.ts and session.ts run in between.
const cookieStore = vi.hoisted(() => ({
  get: vi.fn<(name: string) => { name: string; value: string } | undefined>(),
  set: vi.fn(),
  delete: vi.fn(),
}));

vi.mock("next/headers", () => ({
  cookies: async () => cookieStore,
}));

// Like the real redirect(), this throws, so the action stops there
const redirect = vi.hoisted(() =>
  vi.fn((url: string): never => {
    throw new Error(`NEXT_REDIRECT ${url}`);
  }),
);

vi.mock("next/navigation", () => ({ redirect }));

const fetchMock = vi.fn<typeof fetch>();

const EMAIL = "anna@example.com";
const PASSWORD = "correct horse";
const LOGIN_COOKIE = "access_token=abc.def.ghi; HttpOnly; Max-Age=1800; Path=/; SameSite=lax; Secure";

beforeEach(() => {
  // No cookie in the request unless a test adds one
  cookieStore.get.mockReset();
  cookieStore.set.mockReset();
  cookieStore.delete.mockReset();
  redirect.mockClear();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_URL", "http://api.test");
  vi.stubEnv("COOKIE_SECURE", undefined);
  // The action logs unexpected errors; keep the test output clean
  vi.spyOn(console, "error").mockImplementation(() => {});
});

/** A submitted form, as the browser sends it. */
function form(fields: Record<string, string>): FormData {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) {
    data.set(name, value);
  }
  return data;
}

function jsonResponse(body: unknown, status: number, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

const REGISTERED = () =>
  jsonResponse({ id: 1, email: EMAIL, is_active: true, created_at: "2026-12-22T10:15:00Z" }, 201);
const LOGGED_IN = () =>
  jsonResponse({ id: 1, email: EMAIL, is_active: true, created_at: "2026-12-22T10:15:00Z" }, 200, {
    "Set-Cookie": LOGIN_COOKIE,
  });

/** Make the fake API answer each path with the given response (or error). */
function apiAnswers(routes: Record<string, () => Response | Promise<never>>) {
  fetchMock.mockImplementation(async (input) => {
    const path = new URL(String(input)).pathname;
    const answer = routes[path];
    if (!answer) {
      throw new Error(`unexpected API call: ${path}`);
    }
    return answer();
  });
}

/** The paths and JSON bodies of all API calls, in order. */
function apiCalls() {
  return fetchMock.mock.calls.map(([input, init]) => ({
    path: new URL(String(input)).pathname,
    body: JSON.parse(String(init?.body)),
  }));
}

describe("register", () => {
  it("creates the account, logs in, sets the cookie and goes to /dashboard", async () => {
    apiAnswers({ "/auth/register": REGISTERED, "/auth/login": LOGGED_IN });

    await expect(register(undefined, form({ email: EMAIL, password: PASSWORD }))).rejects.toThrow(
      "NEXT_REDIRECT /dashboard",
    );

    expect(apiCalls()).toEqual([
      { path: "/auth/register", body: { email: EMAIL, password: PASSWORD } },
      { path: "/auth/login", body: { email: EMAIL, password: PASSWORD } },
    ]);
    expect(cookieStore.set).toHaveBeenCalledWith(
      "access_token",
      "abc.def.ghi",
      expect.objectContaining({ httpOnly: true, maxAge: 1800 }),
    );
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/dashboard");
  });

  it("sends the email trimmed and lowercased", async () => {
    apiAnswers({ "/auth/register": REGISTERED, "/auth/login": LOGGED_IN });

    await register(undefined, form({ email: "  Anna@Example.COM ", password: PASSWORD })).catch(
      () => {},
    );

    expect(apiCalls().map((call) => call.body.email)).toEqual([EMAIL, EMAIL]);
  });

  it("returns field errors without calling the API when the form is invalid", async () => {
    const state = await register(undefined, form({ email: "not-an-email", password: "short" }));

    expect(state).toEqual({
      email: "not-an-email",
      fieldErrors: {
        email: ["Enter a valid email address"],
        password: ["Use at least 8 characters"],
      },
    });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(redirect).not.toHaveBeenCalled();
  });

  it("reports missing fields", async () => {
    const state = await register(undefined, new FormData());

    expect(state).toEqual({
      email: "",
      fieldErrors: { email: ["Enter your email"], password: ["Enter a password"] },
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows the API's message under the email field when it is taken (409)", async () => {
    apiAnswers({
      "/auth/register": () => jsonResponse({ detail: "Email already registered" }, 409),
    });

    const state = await register(undefined, form({ email: EMAIL, password: PASSWORD }));

    expect(state).toEqual({ email: EMAIL, fieldErrors: { email: ["Email already registered"] } });
    expect(apiCalls().map((call) => call.path)).toEqual(["/auth/register"]);
    expect(cookieStore.set).not.toHaveBeenCalled();
    expect(redirect).not.toHaveBeenCalled();
  });

  it.each([
    ["the API answers 500", () => jsonResponse({ detail: "Internal Server Error" }, 500)],
    ["the API can't be reached", () => Promise.reject(new TypeError("fetch failed"))],
  ])("shows a generic error when %s", async (_case, answer) => {
    apiAnswers({ "/auth/register": answer });

    const state = await register(undefined, form({ email: EMAIL, password: PASSWORD }));

    expect(state).toEqual({ email: EMAIL, formError: "Something went wrong. Please try again." });
    expect(cookieStore.set).not.toHaveBeenCalled();
    expect(redirect).not.toHaveBeenCalled();
    expect(console.error).toHaveBeenCalled();
  });

  it.each([
    ["the login call fails", () => jsonResponse({ detail: "Internal Server Error" }, 500)],
    ["the login response has no cookie", () => jsonResponse({}, 200)],
  ])("sends the user to /login when %s: the account exists", async (_case, loginAnswer) => {
    apiAnswers({ "/auth/register": REGISTERED, "/auth/login": loginAnswer });

    await expect(register(undefined, form({ email: EMAIL, password: PASSWORD }))).rejects.toThrow(
      "NEXT_REDIRECT /login",
    );

    expect(cookieStore.set).not.toHaveBeenCalled();
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/login");
  });

  it.each([
    ["a validation error", "bad-email", null],
    ["a taken email", EMAIL, () => jsonResponse({ detail: "Email already registered" }, 409)],
    ["an API error", EMAIL, () => jsonResponse({}, 500)],
  ])("never returns the password in the form state (%s)", async (_case, email, registerAnswer) => {
    if (registerAnswer) {
      apiAnswers({ "/auth/register": registerAnswer });
    }
    const secret = "my secret password";

    const state = await register(undefined, form({ email, password: secret }));

    expect(state).toBeDefined();
    expect(JSON.stringify(state)).not.toContain(secret);
  });
});

describe("login", () => {
  const INVALID_CREDENTIALS = () => jsonResponse({ detail: "Invalid email or password" }, 401);

  it("logs in, sets the cookie and goes to /dashboard", async () => {
    apiAnswers({ "/auth/login": LOGGED_IN });

    await expect(login(undefined, form({ email: EMAIL, password: PASSWORD }))).rejects.toThrow(
      "NEXT_REDIRECT /dashboard",
    );

    expect(apiCalls()).toEqual([{ path: "/auth/login", body: { email: EMAIL, password: PASSWORD } }]);
    expect(cookieStore.set).toHaveBeenCalledWith(
      "access_token",
      "abc.def.ghi",
      expect.objectContaining({ httpOnly: true, maxAge: 1800 }),
    );
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/dashboard");
  });

  it("sends the email trimmed and lowercased", async () => {
    apiAnswers({ "/auth/login": LOGGED_IN });

    await login(undefined, form({ email: "  Anna@Example.COM ", password: PASSWORD })).catch(
      () => {},
    );

    expect(apiCalls().map((call) => call.body.email)).toEqual([EMAIL]);
  });

  it("reports missing fields without calling the API", async () => {
    const state = await login(undefined, new FormData());

    expect(state).toEqual({
      email: "",
      fieldErrors: { email: ["Enter your email"], password: ["Enter your password"] },
    });
    expect(fetchMock).not.toHaveBeenCalled();
    expect(redirect).not.toHaveBeenCalled();
  });

  it("returns field errors for an invalid email and an empty password", async () => {
    const state = await login(undefined, form({ email: "not-an-email", password: "" }));

    expect(state).toEqual({
      email: "not-an-email",
      fieldErrors: {
        email: ["Enter a valid email address"],
        password: ["Enter your password"],
      },
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects a password longer than the backend allows without calling the API", async () => {
    const state = await login(undefined, form({ email: EMAIL, password: "x".repeat(129) }));

    expect(state).toEqual({ email: EMAIL, fieldErrors: { password: ["Invalid email or password"] } });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows the API's message for the whole form on wrong credentials (401)", async () => {
    apiAnswers({ "/auth/login": INVALID_CREDENTIALS });

    const state = await login(undefined, form({ email: EMAIL, password: PASSWORD }));

    expect(state).toEqual({ email: EMAIL, formError: "Invalid email or password" });
    expect(cookieStore.set).not.toHaveBeenCalled();
    expect(redirect).not.toHaveBeenCalled();
    // A wrong password is expected, not a server problem
    expect(console.error).not.toHaveBeenCalled();
  });

  it.each([
    ["the API answers 500", () => jsonResponse({ detail: "Internal Server Error" }, 500)],
    ["the API can't be reached", () => Promise.reject(new TypeError("fetch failed"))],
    ["the login response has no cookie", () => jsonResponse({}, 200)],
  ])("shows a generic error when %s", async (_case, answer) => {
    apiAnswers({ "/auth/login": answer });

    const state = await login(undefined, form({ email: EMAIL, password: PASSWORD }));

    expect(state).toEqual({ email: EMAIL, formError: "Something went wrong. Please try again." });
    expect(cookieStore.set).not.toHaveBeenCalled();
    expect(redirect).not.toHaveBeenCalled();
    expect(console.error).toHaveBeenCalled();
  });

  it.each([
    ["a validation error", "bad-email", null],
    ["wrong credentials", EMAIL, INVALID_CREDENTIALS],
    ["an API error", EMAIL, () => jsonResponse({}, 500)],
  ])("never returns the password in the form state (%s)", async (_case, email, loginAnswer) => {
    if (loginAnswer) {
      apiAnswers({ "/auth/login": loginAnswer });
    }
    const secret = "my secret password";

    const state = await login(undefined, form({ email, password: secret }));

    expect(state).toBeDefined();
    expect(JSON.stringify(state)).not.toContain(secret);
  });
});

describe("logout", () => {
  const TOKEN = "abc.def.ghi";
  const LOGGED_OUT = () => new Response(null, { status: 204 });

  /** The request carries the access_token cookie. */
  function loggedIn() {
    cookieStore.get.mockImplementation((name) =>
      name === "access_token" ? { name, value: TOKEN } : undefined,
    );
  }

  /** The cookie must be deleted with the attributes it was set with. */
  function expectCookieDeleted() {
    expect(cookieStore.delete).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({ name: "access_token", path: "/", httpOnly: true, sameSite: "lax" }),
    );
  }

  it("tells the API, deletes the cookie and goes to /login", async () => {
    loggedIn();
    apiAnswers({ "/auth/logout": LOGGED_OUT });

    await expect(logout()).rejects.toThrow("NEXT_REDIRECT /login");

    expect(fetchMock).toHaveBeenCalledOnce();
    const [input, init] = fetchMock.mock.calls[0];
    expect(new URL(String(input)).pathname).toBe("/auth/logout");
    expect(init?.method).toBe("POST");
    expect(new Headers(init?.headers).get("Cookie")).toBe(`access_token=${TOKEN}`);
    expectCookieDeleted();
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/login");
  });

  it("skips the API without a cookie, but still clears and redirects", async () => {
    await expect(logout()).rejects.toThrow("NEXT_REDIRECT /login");

    expect(fetchMock).not.toHaveBeenCalled();
    expectCookieDeleted();
  });

  it.each([
    ["the API answers 500", () => jsonResponse({ detail: "Internal Server Error" }, 500)],
    ["the API can't be reached", () => Promise.reject(new TypeError("fetch failed"))],
  ])("still logs the user out when %s", async (_case, answer) => {
    loggedIn();
    apiAnswers({ "/auth/logout": answer });

    await expect(logout()).rejects.toThrow("NEXT_REDIRECT /login");

    expectCookieDeleted();
    expect(redirect).toHaveBeenCalledExactlyOnceWith("/login");
    expect(console.error).toHaveBeenCalled();
  });
});
