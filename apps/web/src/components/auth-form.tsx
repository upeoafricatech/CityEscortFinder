"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ChevronDown, Eye, EyeOff, Mail } from "lucide-react";
import { GoogleButtonPlaceholder, GoogleSignIn } from "@/components/google-sign-in";
import { ApiError, errorMessage, request, write, type Session } from "@/lib/api";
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
const fields = z.object({ email: z.string(), password: z.string(), adult_policy: z.boolean(), terms_accepted: z.boolean() });
const emailFormat = z.email();
type Fields = z.infer<typeof fields>;

function subscribeToHash(listener: () => void) {
  window.addEventListener("hashchange", listener);
  return () => window.removeEventListener("hashchange", listener);
}

function isEmailTokenMissing() {
  const link = new URLSearchParams(window.location.hash.slice(1));
  return !link.get("uid") || !link.get("token");
}

export function AuthForm({ mode, membership, googleError }: { mode: AuthMode; membership: MembershipSelection | null; googleError?: string }) {
  const router = useRouter();
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean } | null>(null);
  const [complete, setComplete] = useState(false);
  const [signedInEmail, setSignedInEmail] = useState<string | null>(null);
  const [session, setSession] = useState<Session | null | false>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [emailOpen, setEmailOpen] = useState(false);
  const tokenMissing = useSyncExternalStore(subscribeToHash, isEmailTokenMissing, () => false);
  const accountAccess = mode === "register" || mode === "login";
  const email = ["register", "login", "forgot-password"].includes(mode);
  const password = ["register", "login", "reset-password"].includes(mode);
  const tokenAction = mode === "verify" || mode === "reset-password";
  useEffect(() => {
    if (!accountAccess) return;
    const controller = new AbortController();
    request<Session>("auth/session/", { signal: controller.signal })
      .then((session) => {
        if (controller.signal.aborted) return;
        setSession(session);
        setSignedInEmail(session.account?.email ?? null);
      })
      .catch(() => { if (!controller.signal.aborted) setSession(false); });
    return () => controller.abort();
  }, [accountAccess]);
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
    if (mode === "register" && !values.terms_accepted) {
      ctx.addIssue({ code: "custom", path: ["terms_accepted"], message: "Accept the Terms of Use and Disclaimer to continue." });
    }
  });

  const { register, handleSubmit, setError, control, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(schema), defaultValues: { email: "", password: "", adult_policy: false, terms_accepted: false },
  });

  const ageConfirmed = useWatch({ control, name: "adult_policy" });
  const termsAccepted = useWatch({ control, name: "terms_accepted" });
  const signup = mode === "register";
  const googleReady = session && session.google_available && (!signup || (ageConfirmed && termsAccepted));

  async function submit(values: Fields) {
    setFeedback(null);
    const body: Record<string, string | boolean> = {};
    if (email) body.email = values.email.trim();
    if (password) body.password = values.password;
    if (signup) {
      body.adult_policy = values.adult_policy;
      body.terms_accepted = values.terms_accepted;
    }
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
      if (mode === "register") {
        router.replace(membership ? membershipHref("/onboarding", membership) : "/onboarding");
        return;
      }
      if (mode === "login") {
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
        for (const field of ["email", "password", "adult_policy", "terms_accepted"] as const) {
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

  if (accountAccess && signedInEmail) {
    return (
      <div className="stack">
        <p>You’re signed in as <strong>{signedInEmail}</strong>.</p>
        <div className="hero-actions">
          <Link className="button button-primary" href={membership ? membershipHref("/checkout", membership) : "/onboarding"}>
            {membership ? "Continue to checkout" : "Continue listing setup"}
          </Link>
          <Link className="button button-secondary" href="/dashboard">Open account</Link>
          <button type="button" className="plain-button" onClick={async () => {
            await write("auth/logout/");
            setSignedInEmail(null);
          }}>Sign out</button>
        </div>
      </div>
    );
  }

  return (
    <div className="stack auth-form">
      {googleError && !feedback && <p role="alert" className="field-error">{googleError}</p>}
      {tokenAction && tokenMissing && !complete && !feedback && (
        <p role="status" className="auth-method-note">Open this page directly from the link in your email to continue.</p>
      )}
      {signup && <div className="auth-consent">
        <label className="checkbox-label">
          <input type="checkbox" form="account-email-form" aria-invalid={!!errors.adult_policy}
            aria-describedby={errors.adult_policy ? "adult-error" : undefined} {...register("adult_policy")} />
          I’m at least 18 years old.
        </label>
        {errors.adult_policy && <span className="field-error" id="adult-error">{errors.adult_policy.message}</span>}
        <div className="checkbox-label">
          <input id="auth-terms" type="checkbox" form="account-email-form" aria-labelledby="auth-terms-label"
            aria-invalid={!!errors.terms_accepted} aria-describedby={errors.terms_accepted ? "terms-error" : undefined}
            {...register("terms_accepted")} />
          <span id="auth-terms-label"><label htmlFor="auth-terms">I agree to the</label>{" "}
            <Link href="/terms" target="_blank" rel="noopener">Terms of Use</Link>{" and "}
            <Link href="/disclaimer" target="_blank" rel="noopener">Disclaimer</Link>.
          </span>
        </div>
        {errors.terms_accepted && <span className="field-error" id="terms-error">{errors.terms_accepted.message}</span>}
      </div>}
      {accountAccess && !emailOpen && (
        <div className="auth-google">
          {googleReady && session ? (
            <GoogleSignIn signup={signup} csrf={session.csrf_token} membership={membership} />
          ) : <>
            <GoogleButtonPlaceholder signup={signup} description="google-status" />
            <p id="google-status" className="auth-method-note" role="status">
              {session === null ? "Checking Google availability…" : session && session.google_available
                ? "Confirm both options above to continue with Google."
                : "Google is currently unavailable. You can continue with email."}
            </p>
          </>}
        </div>
      )}
      {accountAccess && <button type="button" className="auth-email-toggle" aria-expanded={emailOpen}
        aria-controls="auth-email-options" onClick={() => setEmailOpen((open) => !open)}>
        <Mail size={16} aria-hidden /> {emailOpen ? "Back to account options" : "Use email"} <ChevronDown size={16} aria-hidden />
      </button>}
      <div className="auth-email-options" id="auth-email-options" hidden={accountAccess && !emailOpen}>
        {!complete && (
        <form id="account-email-form" className="stack" onSubmit={handleSubmit(submit)} noValidate>
          {email && (
            <div className="form-field">
              <label htmlFor="auth-email">Email address</label>
              <input id="auth-email" type="email" placeholder="you@example.com" autoComplete="email" aria-invalid={!!errors.email}
                aria-describedby={errors.email ? "email-error" : undefined} {...register("email")} />
              {errors.email && <span className="field-error" id="email-error">{errors.email.message}</span>}
            </div>
          )}
          {password && (
            <div className="form-field">
              <label htmlFor="auth-password">{mode === "reset-password" ? "New password" : "Password"}</label>
              <div className="auth-password"><input id="auth-password" type={showPassword ? "text" : "password"}
                placeholder={signup || mode === "reset-password" ? "Create a password" : "Enter your password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                aria-invalid={!!errors.password} aria-describedby={errors.password ? "password-error" : undefined}
                {...register("password")} />
                <button type="button" className="auth-password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
                </button>
              </div>
              {errors.password && <span className="field-error" id="password-error">{errors.password.message}</span>}
            </div>
          )}
          <button className="button button-primary" disabled={isSubmitting}>{isSubmitting ? "Please wait…" : actionLabels[mode]}</button>
          </form>
        )}
        {feedback && <p role={feedback.error ? "alert" : "status"} className={feedback.error ? "field-error" : "success-text"}>{feedback.message}</p>}
        <div className="form-links">
          {mode === "login" ? <Link href="/auth/forgot-password">Forgot password?</Link> : mode !== "register" && <Link href={mode === "verify" && complete ? "/dashboard" : "/auth/login"}>{mode === "verify" && complete ? "Open account" : "Sign in"}</Link>}
        </div>
      </div>
    </div>
  );
}
