"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { AuthForm } from "./auth-form";
import { DesktopAccountMap } from "./desktop-account-map";
import { MembershipTotal } from "./membership-total";
import { membershipHref, type MembershipSelection } from "@/lib/membership";
import type { MembershipQuote } from "@/lib/membership-catalog";

const modes = {
  register: { title: "Create your account", description: "Start with a private draft and decide later whether to publish." },
  login: { title: "Sign in", description: "Manage your profile and privacy settings." },
};

type Props = {
  initialMode: keyof typeof modes;
  brandName: string;
  brandLogo: string;
  membership: MembershipSelection | null;
  quote: MembershipQuote | null;
  googleError?: string;
  onAuthenticated?: () => void;
};

export function AccountEntry({ initialMode, brandName, brandLogo, membership, quote, googleError, onAuthenticated }: Props) {
  const [mode, setMode] = useState(initialMode);
  const href = (path: "/auth/login" | "/auth/register") => membership ? membershipHref(path, membership) : path;
  return (
    <section className="account-entry" data-mode={mode}>
      <div className="account-entry-main">
        <div className="account-entry-content">
          <nav className="account-entry-tabs" aria-label="Account access">
            {onAuthenticated ? <>
              <button type="button" aria-pressed={mode === "register"} onClick={() => setMode("register")}><span>Create account</span></button>
              <button type="button" aria-pressed={mode === "login"} onClick={() => setMode("login")}><span>Sign in</span></button>
            </> : <>
              <Link href={href("/auth/login")} aria-current={mode === "login" ? "page" : undefined}><span>Sign in</span></Link>
              <Link href={href("/auth/register")} aria-current={mode === "register" ? "page" : undefined}><span>Create an account</span></Link>
            </>}
          </nav>
          <header className="page-heading"><h1>{modes[mode].title}</h1><p>{modes[mode].description}</p></header>
          {quote && <MembershipTotal quote={quote} />}
          <AuthForm key={mode} mode={mode} membership={membership} googleError={googleError} onAuthenticated={onAuthenticated} />
          <Link className="access-back" href="/"><ArrowLeft size={16} aria-hidden />Back to directory</Link>
        </div>
      </div>
      <DesktopAccountMap brandName={brandName} brandLogo={brandLogo} />
    </section>
  );
}
