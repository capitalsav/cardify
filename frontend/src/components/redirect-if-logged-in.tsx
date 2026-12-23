import { redirect } from "next/navigation";

import { getCurrentUser } from "@/lib/dal";

/**
 * Send logged-in users to /dashboard; render nothing otherwise.
 * For pages only logged-out users need, like /login and /register.
 *
 * It reads the session cookie, so put it inside <Suspense>. Only a real user
 * from /auth/me counts, not just the presence of a cookie, so an expired
 * cookie doesn't lock anyone out.
 */
export async function RedirectIfLoggedIn() {
  const user = await getCurrentUser();
  if (user) {
    redirect("/dashboard");
  }
  return null;
}
