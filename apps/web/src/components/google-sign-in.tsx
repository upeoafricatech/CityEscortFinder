"use client";

import Script from "next/script";
import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { rememberMethod } from "@/lib/access-method";
import { ApiError, request } from "@/lib/api";
import type { MembershipSelection } from "@/lib/membership";

type GoogleIdentity = {
  initialize(options: {
    client_id: string;
    nonce: string;
    callback: (response: { credential: string }) => void;
    auto_select: boolean;
    use_fedcm_for_button: boolean;
  }): void;
  renderButton(element: HTMLElement, options: {
    type: "standard";
    theme: "outline" | "filled_black";
    size: "large";
    text: "signin_with" | "signup_with";
    shape: "rectangular";
    logo_alignment: "center";
    width: number;
  }): void;
};

function identity() {
  return (window as Window & { google?: { accounts?: { id: GoogleIdentity } } }).google?.accounts?.id;
}

export function GoogleButtonPlaceholder({ signup, description }: { signup: boolean; description?: string }) {
  return (
    <button className="auth-google-placeholder" type="button" aria-describedby={description} disabled>
      <Image unoptimized src="/google-g.png" width={18} height={18} alt="" />
      <span>{signup ? "Sign up with Google" : "Sign in with Google"}</span>
    </button>
  );
}

const messages: Record<string, string> = {
  restart: "That Google session expired. Try again.",
  failed: "Google sign-in couldn’t be verified. Try again or use email.",
  email: "This email already has an account. Sign in with your email and password.",
  register: "This Google account is new here. Create an account to continue.",
};

export function GoogleSignIn({ signup, csrf, membership, onPending, onAuthenticated }: {
  onAuthenticated?: () => void;
  onPending: (pending: boolean) => void;
  signup: boolean;
  csrf: string;
  membership: MembershipSelection | null;
}) {
  const router = useRouter();
  const [loaded, setLoaded] = useState(false);
  const [state, setState] = useState<"loading" | "ready" | "signing-in" | "error">("loading");
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const container = useRef<HTMLDivElement>(null);
  const plan = membership?.plan;
  const country = membership?.country;
  const days = membership?.days;

  useEffect(() => {
    const google = loaded && identity();
    const element = container.current;
    if (!google || !element) return;
    const controller = new AbortController();
    const post = (body: object): RequestInit => ({
      method: "POST",
      signal: controller.signal,
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(body),
    });
    let submitted = false;
    let observer: ResizeObserver | undefined;
    function fail(cause: unknown) {
      if (controller.signal.aborted) return;
      onPending(false);
      const reason = cause instanceof ApiError ? cause.fields.reason : undefined;
      setError(typeof reason === "string" ? messages[reason] ?? messages.failed : "Google sign-in couldn’t load. Try again or use email.");
      setState("error");
    }
    void request<{ client_id: string; nonce: string }>("auth/google/prepare/", post({
      register: signup, adult_policy: signup, terms_accepted: signup,
      ...(plan && country && days ? { selection: { plan, country, days } } : {}),
    })).then(({ client_id, nonce }) => {
      if (controller.signal.aborted) return;
      google.initialize({
        client_id, nonce, auto_select: false, use_fedcm_for_button: true,
        callback: ({ credential }) => {
          if (controller.signal.aborted || submitted) return;
          submitted = true;
          onPending(true);
          setState("signing-in");
          void request<{ next: string }>("auth/google/credential/", post({ credential }))
            .then(({ next }) => {
              if (controller.signal.aborted) return;
              rememberMethod("google");
              if (onAuthenticated) onAuthenticated();
              else router.replace(next);
            })
            .catch(fail);
        },
      });
      let previousWidth = 0;
      const render = () => {
        const width = Math.min(400, Math.floor(element.clientWidth));
        if (!width || width === previousWidth) return;
        previousWidth = width;
        element.replaceChildren();
        // Keep the large, standard FedCM button so Google can show an approved returning account.
        google.renderButton(element, {
          type: "standard", size: "large", shape: "rectangular", logo_alignment: "center",
          theme: window.matchMedia("(max-width: 839px)").matches ? "outline" : document.documentElement.dataset.theme === "dark" ? "filled_black" : "outline",
          text: signup ? "signup_with" : "signin_with", width,
        });
      };
      render();
      observer = new ResizeObserver(render);
      observer.observe(element);
      setState("ready");
    }).catch(fail);
    return () => {
      controller.abort();
      observer?.disconnect();
      element.replaceChildren();
    };
  }, [loaded, signup, csrf, plan, country, days, router, attempt, onPending, onAuthenticated]);

  return (
    <div className="google-access">
      <Script src="https://accounts.google.com/gsi/client" onReady={() => {
        if (identity()) setLoaded(true);
        else setState("error");
      }} onError={() => setState("error")} />
      <div ref={container} className="google-render-target" aria-hidden={state === "loading" || undefined}
        hidden={state === "error" || state === "signing-in"} />
      {state === "loading" && <>
        <GoogleButtonPlaceholder signup={signup} description="google-loading" />
        <p id="google-loading" className="auth-method-note" role="status">Opening Google sign-in…</p>
      </>}
      {state === "signing-in" && <p role="status">Signing in with Google…</p>}
      {state === "error" && <div className="google-access-error">
        <GoogleButtonPlaceholder signup={signup} description="google-load-error" />
        <p id="google-load-error" className="auth-method-note" role="status">{error || "Google sign-in couldn’t load. You can use email below."}</p>
        {loaded && <button className="plain-button" type="button" onClick={() => {
          setState("loading");
          setError("");
          setAttempt((value) => value + 1);
        }}>Try Google again</button>}
      </div>}
    </div>
  );
}
