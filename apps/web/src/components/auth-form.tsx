"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { rememberMethod, useLastMethod, type AccessMethod } from "@/lib/access-method";
import { ArrowRight, CircleCheck, Eye, EyeOff, History, Mail } from "lucide-react";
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
const fields = z.object({ display_name: z.string(), email: z.string(), password: z.string(), adult_policy: z.boolean(), terms_accepted: z.boolean() });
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

export function AuthForm({ mode, membership, googleError, onAuthenticated }: { onAuthenticated?: () => void; mode: AuthMode; membership: MembershipSelection | null; googleError?: string }) {
  const router = useRouter();
  const lastMethod = useLastMethod();
  const [choice, setChoice] = useState<AccessMethod | null>(null);
  const [googlePending, setGooglePending] = useState(false);
  const [feedback, setFeedback] = useState<{ message: string; error?: boolean } | null>(null);
  const [complete, setComplete] = useState(false);
  const [signedInEmail, setSignedInEmail] = useState<string | null>(null);
  const [session, setSession] = useState<Session | null | false>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [signingOut, setSigningOut] = useState(false);
  const tokenMissing = useSyncExternalStore<boolean | null>(subscribeToHash, isEmailTokenMissing, () => null);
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
        if (session.account && onAuthenticated) return onAuthenticated();
        setSession(session);
        setSignedInEmail(session.account?.email ?? null);
      })
      .catch(() => { if (!controller.signal.aborted) setSession(false); });
    return () => controller.abort();
  }, [accountAccess, attempt, onAuthenticated]);
  const schema = fields.superRefine((values, ctx) => {
    if (email && !emailFormat.safeParse(values.email.trim()).success) {
      ctx.addIssue({ code: "custom", path: ["email"], message: "Enter a valid email address." });
    }
    if (password && (values.password.length < (mode === "login" ? 1 : 8) || values.password.length > 128)) {
      ctx.addIssue({ code: "custom", path: ["password"], message: mode === "login" ? "Enter your password." : "Use 8–128 characters." });
    }
    if (mode === "register" && (!/\p{L}/u.test(values.display_name) || /@|:\/\//.test(values.display_name))) {
      ctx.addIssue({ code: "custom", path: ["display_name"], message: "Choose a public name without an email address or link." });
    }
    if (mode === "register" && !values.adult_policy) {
      ctx.addIssue({ code: "custom", path: ["adult_policy"], message: "Confirm that you’re at least 18." });
    }
    if (mode === "register" && !values.terms_accepted) {
      ctx.addIssue({ code: "custom", path: ["terms_accepted"], message: "Accept the Terms of Use and Disclaimer to continue." });
    }
  });

  const { register, handleSubmit, setError, clearErrors, resetField, control, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(schema), defaultValues: { display_name: "", email: "", password: "", adult_policy: false, terms_accepted: false },
  });

  const ageConfirmed = useWatch({ control, name: "adult_policy" });
  const termsAccepted = useWatch({ control, name: "terms_accepted" });
  const signup = mode === "register";
  const hasGoogle = Boolean(accountAccess && session && session.google_available);
  const method = hasGoogle ? choice ?? lastMethod ?? "google" : "email";
  const checking = accountAccess && session === null;
  const googleReady = !signup || (ageConfirmed && termsAccepted);

  function switchMethod() {
    if (isSubmitting || googlePending) return;
    if (method === "email") resetField("password");
    setShowPassword(false);
    setFeedback(null);
    clearErrors(["display_name", "email", "password"]);
    setChoice(method === "google" ? "email" : "google");
  }

  async function submit(values: Fields) {
    setFeedback(null);
    const body: Record<string, string | boolean> = {};
    if (email) body.email = values.email.trim();
    if (password) body.password = values.password;
    if (signup) {
      body.display_name = values.display_name.trim();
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
      if (accountAccess) {
        rememberMethod("email");
        if (onAuthenticated) return onAuthenticated();
      }
      if (mode === "register") {
        router.replace(membership ? membershipHref("/onboarding", membership) : "/onboarding");
        return;
      }
      if (mode === "login") {
        router.replace(membership ? membershipHref("/checkout", membership) : "/dashboard");
        return;
      }
      if (tokenAction) history.replaceState(history.state, "", location.pathname);
      setComplete(true);
      const message = mode === "verify" ? "Your email is confirmed." : mode === "reset-password"
        ? "Your password was updated." : "If an eligible account exists, you’ll receive a reset link.";
      setFeedback({ message });
    } catch (error) {
      let fieldError = false;
      if (error instanceof ApiError) {
        for (const field of ["display_name", "email", "password", "adult_policy", "terms_accepted"] as const) {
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
      <div className="stack auth-signed-in">
        {feedback && <p role="alert" className="field-error">{feedback.message}</p>}
        <p>You’re signed in as <strong>{signedInEmail}</strong>.</p>
        <div className="hero-actions">
          <Link className="button button-primary" href={membership ? membershipHref("/checkout", membership) : "/onboarding"}>
            {membership ? "Continue to checkout" : "Continue listing setup"}
          </Link>
          <Link className="button button-secondary" href="/dashboard">Open account</Link>
          <button type="button" className="plain-button" disabled={signingOut} onClick={async () => {
            setSigningOut(true);
            setFeedback(null);
            try {
              await write("auth/logout/", {}, "POST", signedInEmail);
              setSignedInEmail(null);
              setSession(null);
              setAttempt((value) => value + 1);
            } catch (error) {
              setFeedback({ message: errorMessage(error), error: true });
            } finally {
              setSigningOut(false);
            }
          }}>Sign out</button>
        </div>
      </div>
    );
  }

  if (complete) {
    return <div className="stack auth-result">
      <CircleCheck size={30} aria-hidden />
      <p role="status">{feedback?.message}</p>
      {mode === "verify" && <Link className="button button-primary" href="/onboarding">Continue listing setup</Link>}
      <Link className="button button-secondary" href={mode === "verify" ? "/dashboard" : "/auth/login"}>
        {mode === "verify" ? "Open account" : "Sign in"}
      </Link>
    </div>;
  }

  const missing = tokenAction && tokenMissing;
  return (
    <div className="stack auth-form">
      {googleError && choice === null && !feedback && <p role="alert" className="field-error">{googleError}</p>}
      {accountAccess && session === false && <div className="auth-retry">
        <p role="alert">Couldn’t check your session.</p>
        <button type="button" className="text-link" onClick={() => {
          setSession(null);
          setAttempt((value) => value + 1);
        }}>Retry</button>
      </div>}
      {signup && <div className="auth-consent">
        <label className="checkbox-label">
          <input type="checkbox" disabled={googlePending || isSubmitting} aria-invalid={!!errors.adult_policy}
            aria-describedby={errors.adult_policy ? "adult-error" : undefined} {...register("adult_policy")} />
          I’m at least 18 years old.
        </label>
        {errors.adult_policy && <span className="field-error" id="adult-error">{errors.adult_policy.message}</span>}
        <div className="checkbox-label">
          <input id="auth-terms" type="checkbox" disabled={googlePending || isSubmitting} aria-labelledby="auth-terms-label"
            aria-invalid={!!errors.terms_accepted} aria-describedby={errors.terms_accepted ? "terms-error" : undefined}
            {...register("terms_accepted")} />
          <span id="auth-terms-label"><label htmlFor="auth-terms">I agree to the</label>{" "}
            <Link href="/terms" target="_blank" rel="noopener">Terms of Use</Link>{" and "}
            <Link href="/disclaimer" target="_blank" rel="noopener">Disclaimer</Link>.
          </span>
        </div>
        {errors.terms_accepted && <span className="field-error" id="terms-error">{errors.terms_accepted.message}</span>}
      </div>}
      {checking && <p className="auth-method-note" role="status">Checking sign-in options…</p>}
      {!checking && accountAccess && lastMethod === method && (
        <span className="auth-last-used"><History size={14} aria-hidden />Last used on this browser</span>
      )}
      {session && method === "google" && (
        <div className="auth-google">
          {googleReady ? (
            <GoogleSignIn onAuthenticated={onAuthenticated} onPending={setGooglePending} signup={signup} csrf={session.csrf_token} membership={membership} />
          ) : <>
            <GoogleButtonPlaceholder signup={signup} description="google-status" />
            <p id="google-status" className="auth-method-note" role="status">
              Confirm both options above to continue with Google.
            </p>
          </>}
        </div>
      )}
      {!checking && method === "email" && (missing ? <p role="status" className="auth-method-note">Open this page directly from the link in your email to continue.</p> : (
        <form id="account-email-form" method="post" className="stack" onSubmit={handleSubmit(submit)} noValidate>
          {signup && (
            <div className="form-field">
              <label htmlFor="auth-display-name">Public username</label>
              <input id="auth-display-name" autoComplete="nickname" maxLength={60} required
                placeholder="Your listing name" aria-invalid={!!errors.display_name}
                aria-describedby={errors.display_name ? "name-error" : "name-hint"} {...register("display_name")} />
              {errors.display_name ? <span className="field-error" id="name-error">{errors.display_name.message}</span>
                : <small id="name-hint">Use a nickname to keep your full name private. You can edit it before publishing.</small>}
            </div>
          )}
          {email && (
            <div className="form-field">
              <label htmlFor="auth-email">Email address</label>
              <input id="auth-email" type="email" placeholder="you@example.com" autoCapitalize="none" spellCheck={false} autoComplete={mode === "login" ? "username" : "email"} aria-invalid={!!errors.email}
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
                aria-invalid={!!errors.password} aria-describedby={errors.password ? "password-error" : mode !== "login" ? "password-hint" : undefined}
                {...register("password")} />
                <button type="button" className="auth-password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? <EyeOff size={18} aria-hidden /> : <Eye size={18} aria-hidden />}
                </button>
              </div>
              {mode !== "login" && !errors.password && <small id="password-hint">Use 8–128 characters.</small>}
              {errors.password && <span className="field-error" id="password-error">{errors.password.message}</span>}
            </div>
          )}
          {mode === "login" && <div className="form-links">
            <Link href="/auth/forgot-password">Forgot password?</Link>
          </div>}
          <button className="button button-primary" disabled={isSubmitting || tokenMissing === null || (accountAccess && session === null)}>
            {isSubmitting ? "Please wait…" : actionLabels[mode]}
            {accountAccess && !isSubmitting && <ArrowRight size={18} aria-hidden />}
          </button>
        </form>
      ))}
      {feedback && <p role="alert" className="field-error">{feedback.message}</p>}
      {hasGoogle && <div className="auth-alternative">
        <span className="auth-divider">Or</span>
        <button type="button" className="auth-switch" onClick={switchMethod} disabled={isSubmitting || googlePending}>
          {method === "google" ? <><Mail size={18} aria-hidden />Use email instead</> : "Use Google instead"}
        </button>
      </div>}
      {tokenAction && (missing || feedback?.error) && (
        <Link className="button button-secondary" href={mode === "verify" ? "/dashboard" : "/auth/forgot-password"}>
          <Mail size={18} aria-hidden />{mode === "verify" ? "Check email status in account" : "Request a new link"}
        </Link>
      )}
      {!accountAccess && <div className="form-links"><Link href="/auth/login">Back to sign in</Link></div>}
    </div>
  );
}
