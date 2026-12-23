// Validation of the register and login forms, with the backend's rules
// (app/schemas/user.py), so bad input is caught before calling the API.
// No "server-only": safe to use in client components too.
import * as z from "zod";

// Same limits as the backend
export const MIN_PASSWORD_LENGTH = 8;
export const MAX_PASSWORD_LENGTH = 128;

/**
 * Trimmed and lowercased like the backend's NormalizedEmail. Trimming must
 * happen before the email check (hence pipe), or " anna@example.com" fails.
 */
const email = z
  .string({ error: "Enter your email" })
  .trim()
  .toLowerCase()
  .pipe(z.email({ error: "Enter a valid email address" }));

/** Body of POST /auth/register. Passwords are never trimmed: spaces count. */
export const RegisterSchema = z.object({
  email,
  password: z
    .string({ error: "Enter a password" })
    .min(MIN_PASSWORD_LENGTH, { error: `Use at least ${MIN_PASSWORD_LENGTH} characters` })
    .max(MAX_PASSWORD_LENGTH, { error: `Use at most ${MAX_PASSWORD_LENGTH} characters` }),
});

/**
 * Body of POST /auth/login. No minimum length, like the backend: a short
 * password is just a wrong password, and gets the API's
 * "Invalid email or password" rather than a hint about the rules.
 */
export const LoginSchema = z.object({
  email,
  password: z
    .string({ error: "Enter your password" })
    .min(1, { error: "Enter your password" })
    .max(MAX_PASSWORD_LENGTH, { error: "Invalid email or password" }),
});

export type RegisterInput = z.infer<typeof RegisterSchema>;
export type LoginInput = z.infer<typeof LoginSchema>;
