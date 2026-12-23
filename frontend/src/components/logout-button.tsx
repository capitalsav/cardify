"use client";
// A form with one button: submitting it runs the logout Server Action, which
// deletes the cookie and redirects to /login. Client-side only for the
// pending state, so a slow API doesn't leave the button looking dead.

import { useFormStatus } from "react-dom";

import { logout } from "@/app/actions/auth";
import { Button } from "@/components/ui/button";

export function LogoutButton() {
  return (
    <form action={logout}>
      <SubmitButton />
    </form>
  );
}

// useFormStatus reads the form it is inside, so it must be a child of <form>
function SubmitButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" size="sm" disabled={pending}>
      {pending ? "Logging out…" : "Log out"}
    </Button>
  );
}
