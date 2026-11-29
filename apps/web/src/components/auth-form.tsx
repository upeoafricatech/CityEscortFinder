"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ApiError, errorMessage, write } from "@/lib/api";
import { membershipHref, type MembershipSelection } from "@/lib/membership";

export type AuthMode = "register" | "login" | "forgot-password" | "reset-password" | "verify";

const paths: Record<AuthMode, string> = {
  register: "register", login: "login", "forgot-password": "password/forgot",
  "reset-password": "password/reset", verify: "verify",
};
const actionLabels: Record<AuthMode, string> = {
  register: "Create account", login: "Sign in", "forgot-password": "Send reset link",
  "reset-password": "Save new password", verify: "Confirm email",
};
const fields = z.object({ email: z.string(), password: z.string(), adult_policy: z.boolean() });
const emailFormat = z.email();
type Fields = z.infer<typeof fields>;

export function AuthForm({ mode, membership }: { mode: AuthMode; membership: MembershipSelection | null }) {
  const router = useRouter();
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean } | null>(null);
  const [complete, setComplete] = useState(false);
  const email = ["register", "login", "forgot-password"].includes(mode);
  const password = ["register", "login", "reset-password"].includes(mode);
  const tokenAction = mode === "verify" || mode === "reset-password";
  const schema = fields.superRefine((values, ctx) => {
    if (email && !emailFormat.safeParse(values.email.trim()).success) {
      ctx.addIssue({ code: "custom", path: ["email"], message: "Enter a valid email address." });
    }
    if (password && (values.password.length < (mode === "login" ? 1 : 8) || values.password.length > 128)) {
      ctx.addIssue({ code: "custom", path: ["password"], message: mode === "login" ? "Enter your password." : "Use 8–128 characters." });
    }
    if (mode === "register" && !values.adult_policy) {
      ctx.addIssue({ code: "custom", path: ["adult_policy"], message: "Confirm that you’re at least 18." });
    }
  });

  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(schema), defaultValues: { email: "", password: "", adult_policy: false },
  });

  async function submit(values: Fields) {
    setFeedback(null);
    const body: Record<string, string | boolean> = {};
    if (email) body.email = values.email.trim();
    if (password) body.password = values.password;
    if (mode === "register") body.adult_policy = values.adult_policy;
    if (tokenAction) {
      const link = new URLSearchParams(location.hash.slice(1));
      const uid = link.get("uid");
      const token = link.get("token");
      if (!uid || !token) {
        setFeedback({ message: "Open the link from your email and try again.", error: true });
        return;
      }
      body.uid = uid;
      body.token = token;
    }

    try {
      await write(`auth/${paths[mode]}/`, body);
      if (mode === "login" || mode === "register") {
        router.replace(membership ? membershipHref("/checkout", membership) : "/dashboard");
        return;
      }
      if (tokenAction) history.replaceState(null, "", location.pathname);
      setComplete(true);
      const message = mode === "verify" ? "Your email is confirmed." : mode === "reset-password"
        ? "Your password was updated." : "If an eligible account exists, you’ll receive a reset link.";
      setFeedback({ message });
    } catch (error) {
      let fieldError = false;
      if (error instanceof ApiError) {
        for (const field of ["email", "password", "adult_policy"] as const) {
          const messages = error.fields[field];
          if (Array.isArray(messages) && typeof messages[0] === "string") {
            setError(field, { message: messages[0] });
            fieldError = true;
          }
        }
      }
      if (!fieldError) setFeedback({ message: errorMessage(error), error: true });
    }
  }

  return (
    <div className="stack">
      {!complete && (
        <form className="stack" onSubmit={handleSubmit(submit)} noValidate>
          {email && (
            <div className="form-field">
              <label htmlFor="auth-email">Email address</label>
              <input id="auth-email" type="email" autoComplete="email" aria-invalid={!!errors.email}
                aria-describedby={errors.email ? "email-error" : undefined} {...register("email")} />
              {errors.email && <span className="field-error" id="email-error">{errors.email.message}</span>}
            </div>
          )}
          {password && (
            <div className="form-field">
              <label htmlFor="auth-password">{mode === "reset-password" ? "New password" : "Password"}</label>
              <input id="auth-password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"}
                aria-invalid={!!errors.password} aria-describedby={errors.password ? "password-error" : undefined}
                {...register("password")} />
              {errors.password && <span className="field-error" id="password-error">{errors.password.message}</span>}
            </div>
          )}
          {mode === "register" && (
            <div className="form-field">
              <label className="checkbox-label">
                <input type="checkbox" aria-invalid={!!errors.adult_policy}
                  aria-describedby={errors.adult_policy ? "adult-error" : undefined} {...register("adult_policy")} />
                I’m at least 18 years old.
              </label>
              {errors.adult_policy && <span className="field-error" id="adult-error">{errors.adult_policy.message}</span>}
            </div>
          )}
          <button className="button button-primary" disabled={isSubmitting}>{isSubmitting ? "Please wait…" : actionLabels[mode]}</button>
        </form>
      )}
      {feedback && <p role={feedback.error ? "alert" : "status"} className={feedback.error ? "field-error" : "success-text"}>{feedback.message}</p>}
      <div className="form-links">
        {mode === "login" ? <><Link href="/auth/forgot-password">Forgot password?</Link><Link href={membership ? membershipHref("/auth/register", membership) : "/auth/register"}>Create an account</Link></> : <Link href={mode === "verify" && complete ? "/dashboard" : membership ? membershipHref("/auth/login", membership) : "/auth/login"}>{mode === "verify" && complete ? "Open account" : "Sign in"}</Link>}
      </div>
    </div>
  );
}
