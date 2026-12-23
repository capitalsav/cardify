import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { getCurrentUser } from "@/lib/dal";
import { RegisterForm } from "./register-form";

export const metadata: Metadata = {
  title: "Create an account · Cardify",
};

export default function RegisterPage() {
  return (
    <main className="flex min-h-screen items-center justify-center p-4">
      {/* Reads the session cookie, so it must sit behind a Suspense boundary.
          Everything else is static and prerenders, so the form shows instantly. */}
      <Suspense fallback={null}>
        <RedirectIfLoggedIn />
      </Suspense>

      <Card className="w-full max-w-sm">
        <CardHeader className="text-center">
          <CardTitle className="text-xl">Create an account</CardTitle>
          <CardDescription>
            Sign up to start generating flashcards.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <RegisterForm />
        </CardContent>
        <CardFooter className="justify-center text-muted-foreground">
          <p>
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              Log in
            </Link>
          </p>
        </CardFooter>
      </Card>
    </main>
  );
}

// Logged-in users don't need this page. Only a real user from /auth/me counts,
// not just the presence of a cookie, so an expired cookie doesn't lock anyone out.
async function RedirectIfLoggedIn() {
  const user = await getCurrentUser();
  if (user) {
    redirect("/dashboard");
  }
  return null;
}
