"use server";
// Server Actions for the auth forms. They run on the Next.js server; the
// browser only sends the form fields and gets back AuthFormState or a redirect.

import { redirect } from "next/navigation";
import * as z from "zod";

import { ApiError, apiFetch } from "@/lib/api";
import { deleteAuthCookie, getAccessToken, setAuthCookie } from "@/lib/session";
import { LoginSchema, RegisterSchema } from "@/lib/validation/auth";

/** What an auth form shows after a failed submit (useActionState's state). */
export type AuthFormState =
  | {
      /** Messages under each field */
      fieldErrors?: { email?: string[]; password?: string[] };
      /** A message for the whole form */
      formError?: string;
      /**
       * The submitted email, to fill the field again: React clears the form
       * after an action. Never the password.
       */
      email?: string;
    }
  | undefined;

const GENERIC_ERROR = "Something went wrong. Please try again.";

/**
 * Create an account, log it in and go to /dashboard.
 *
 * Steps: validate the form, POST /auth/register, POST /auth/login, copy the
 * token cookie to the browser. If registration worked but the login didn't,
 * the account exists, so the user is sent to /login to log in themselves.
 */
export async function register(
  _previousState: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const email = submittedEmail(formData);

  // 1. Validate with the backend's rules, before calling the API
  const parsed = RegisterSchema.safeParse({
    email: formData.get("email"),
    password: formData.get("password"),
  });
  if (!parsed.success) {
    return { email, fieldErrors: z.flattenError(parsed.error).fieldErrors };
  }

  // 2. Create the account
  try {
    await apiFetch("/auth/register", { method: "POST", json: parsed.data });
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      return { email, fieldErrors: { email: [error.message] } };
    }
    console.error("Registration failed:", error);
    return { email, formError: GENERIC_ERROR };
  }

  // 3. Log in. The register endpoint sets no cookie, so this is a second call.
  let loggedIn = false;
  try {
    const response = await apiFetch("/auth/login", { method: "POST", json: parsed.data });
    await setAuthCookie(response);
    loggedIn = true;
  } catch (error) {
    console.error("Login after registration failed:", error);
  }

  // Outside try/catch: redirect() works by throwing, and catch would swallow it
  redirect(loggedIn ? "/dashboard" : "/login");
}

/**
 * Log in and go to /dashboard.
 *
 * Steps: validate the form, POST /auth/login, copy the token cookie to the
 * browser. A wrong email or password gets the backend's single message
 * "Invalid email or password", which doesn't reveal which one was wrong.
 */
export async function login(
  _previousState: AuthFormState,
  formData: FormData,
): Promise<AuthFormState> {
  const email = submittedEmail(formData);

  // 1. Validate, before calling the API
  const parsed = LoginSchema.safeParse({
    email: formData.get("email"),
    password: formData.get("password"),
  });
  if (!parsed.success) {
    return { email, fieldErrors: z.flattenError(parsed.error).fieldErrors };
  }

  // 2. Log in and copy the token cookie to the browser
  try {
    const response = await apiFetch("/auth/login", { method: "POST", json: parsed.data });
    await setAuthCookie(response);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return { email, formError: error.message };
    }
    console.error("Login failed:", error);
    return { email, formError: GENERIC_ERROR };
  }

  // Outside try/catch: redirect() works by throwing, and catch would swallow it
  redirect("/dashboard");
}

/**
 * Log out and go to /login.
 *
 * The browser's cookie is what keeps the user logged in, so deleting it here
 * is what logs them out. FastAPI is told too (it doesn't revoke tokens yet, but
 * might later); if that call fails, the user is still logged out.
 */
export async function logout(): Promise<void> {
  const accessToken = await getAccessToken();
  if (accessToken) {
    try {
      await apiFetch("/auth/logout", { method: "POST", accessToken });
    } catch (error) {
      console.error("Logout API call failed:", error);
    }
  }

  await deleteAuthCookie();
  redirect("/login");
}

/** The email as typed, to refill the field; "" if it's missing. */
function submittedEmail(formData: FormData): string {
  const email = formData.get("email");
  return typeof email === "string" ? email : "";
}
