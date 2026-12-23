"use client";
// The login form. It runs in the browser only to show errors and the
// pending state; the login Server Action does the work on the server.

import { useActionState } from "react";

import { login } from "@/app/actions/auth";
import { FieldError } from "@/components/field-error";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function LoginForm() {
  // state: what the action returned last time (undefined before the first submit)
  // pending: true while the action runs
  const [state, formAction, pending] = useActionState(login, undefined);

  const emailErrors = state?.fieldErrors?.email;
  const passwordErrors = state?.fieldErrors?.password;

  return (
    <form action={formAction} className="flex flex-col gap-4" noValidate>
      <div className="flex flex-col gap-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          required
          // React clears the form after an action, so refill the email
          defaultValue={state?.email}
          aria-invalid={emailErrors ? true : undefined}
          aria-describedby={emailErrors ? "email-error" : undefined}
        />
        <FieldError id="email-error" messages={emailErrors} />
      </div>

      <div className="flex flex-col gap-2">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          aria-invalid={passwordErrors ? true : undefined}
          aria-describedby={passwordErrors ? "password-error" : undefined}
        />
        <FieldError id="password-error" messages={passwordErrors} />
      </div>

      {/* Wrong email or password: one message for the whole form */}
      {state?.formError && (
        <p role="alert" className="text-sm text-destructive">
          {state.formError}
        </p>
      )}

      <Button type="submit" className="w-full" disabled={pending}>
        {pending ? "Logging in…" : "Log in"}
      </Button>
    </form>
  );
}
