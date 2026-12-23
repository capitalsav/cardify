import { describe, expect, it } from "vitest";
import * as z from "zod";

import {
  LoginSchema,
  MAX_PASSWORD_LENGTH,
  MIN_PASSWORD_LENGTH,
  RegisterSchema,
} from "./auth";

/** The per-field error messages a form would show, or undefined if the input is valid. */
function fieldErrors(schema: z.ZodType, input: unknown) {
  const result = schema.safeParse(input);
  return result.success ? undefined : z.flattenError(result.error).fieldErrors;
}

const VALID_EMAIL = "anna@example.com";
const VALID_PASSWORD = "correct horse";

describe("RegisterSchema", () => {
  it("trims and lowercases the email, like the backend", () => {
    const data = RegisterSchema.parse({ email: "  Anna@Example.COM ", password: VALID_PASSWORD });

    expect(data.email).toBe("anna@example.com");
  });

  it("keeps the password exactly as typed, spaces included", () => {
    const data = RegisterSchema.parse({ email: VALID_EMAIL, password: "  spaced out  " });

    expect(data.password).toBe("  spaced out  ");
  });

  it.each(["not-an-email", "anna@", "@example.com", "anna example.com", "", "   "])(
    "rejects the email %j",
    (email) => {
      expect(fieldErrors(RegisterSchema, { email, password: VALID_PASSWORD })).toEqual({
        email: ["Enter a valid email address"],
      });
    },
  );

  it("accepts passwords at the length limits", () => {
    for (const length of [MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH]) {
      const password = "a".repeat(length);
      expect(RegisterSchema.safeParse({ email: VALID_EMAIL, password }).success).toBe(true);
    }
  });

  it("rejects a password that is too short", () => {
    const password = "a".repeat(MIN_PASSWORD_LENGTH - 1);

    expect(fieldErrors(RegisterSchema, { email: VALID_EMAIL, password })).toEqual({
      password: ["Use at least 8 characters"],
    });
  });

  it("rejects a password that is too long", () => {
    const password = "a".repeat(MAX_PASSWORD_LENGTH + 1);

    expect(fieldErrors(RegisterSchema, { email: VALID_EMAIL, password })).toEqual({
      password: ["Use at most 128 characters"],
    });
  });

  it("reports missing fields (FormData.get returns null for them)", () => {
    expect(fieldErrors(RegisterSchema, { email: null, password: null })).toEqual({
      email: ["Enter your email"],
      password: ["Enter a password"],
    });
  });
});

describe("LoginSchema", () => {
  it("trims and lowercases the email, like the backend", () => {
    const data = LoginSchema.parse({ email: " Anna@Example.COM", password: VALID_PASSWORD });

    expect(data.email).toBe("anna@example.com");
  });

  it("accepts a short password: the API answers it like any wrong password", () => {
    expect(LoginSchema.safeParse({ email: VALID_EMAIL, password: "x" }).success).toBe(true);
  });

  it("requires a password", () => {
    expect(fieldErrors(LoginSchema, { email: VALID_EMAIL, password: "" })).toEqual({
      password: ["Enter your password"],
    });
  });

  it("rejects a too-long password with the same message as wrong credentials", () => {
    const password = "a".repeat(MAX_PASSWORD_LENGTH + 1);

    expect(fieldErrors(LoginSchema, { email: VALID_EMAIL, password })).toEqual({
      password: ["Invalid email or password"],
    });
  });

  it("reports missing fields", () => {
    expect(fieldErrors(LoginSchema, { email: null, password: null })).toEqual({
      email: ["Enter your email"],
      password: ["Enter your password"],
    });
  });
});
