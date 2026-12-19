import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { notFound } from "next/navigation";
import { DesktopAccountMap } from "@/components/desktop-account-map";
import { AuthForm, type AuthMode } from "@/components/auth-form";
import { MembershipTotal } from "@/components/membership-total";
import { membershipHref, readMembershipSelection } from "@/lib/membership";
import { readMembershipQuote } from "@/lib/membership-catalog";
import { readSiteBrand } from "@/lib/public-api";
import "./auth.css";

const modes: Record<AuthMode, { title: string; description: string }> = {
  register: { title: "Create your account", description: "Start with a private draft and decide later whether to publish." },
  login: { title: "Sign in", description: "Manage your profile and privacy settings." },
  "forgot-password": { title: "Forgot your password?", description: "Request a secure reset link by email." },
  "reset-password": { title: "Choose a new password", description: "Use a strong password unique to this account." },
  verify: { title: "Confirm your email", description: "Confirm the email address used for your account." },
};

const googleErrors = {
  restart: "That Google sign-in has expired or was cancelled. Try again or use email.",
  failed: "We couldn’t sign you in with Google. Try again or use email.",
  email: "An account already uses that email. Sign in with your email and password.",
  register: "Create an account first to continue with Google.",
};

export const metadata: Metadata = { title: "Account access", robots: { index: false, follow: false } };

export default async function AuthPage({ params, searchParams }: {
  params: Promise<{ mode: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { mode } = await params;
  if (!Object.hasOwn(modes, mode)) notFound();
  const kind = mode as AuthMode;
  const query = await searchParams;
  const selection = kind === "login" || kind === "register" ? readMembershipSelection(query) : null;
  const googleError = typeof query.google === "string" && Object.hasOwn(googleErrors, query.google)
    ? googleErrors[query.google as keyof typeof googleErrors] : undefined;
  if (kind === "login" || kind === "register") {
    const [brand, quote] = await Promise.all([
      readSiteBrand(),
      selection ? readMembershipQuote(selection) : null,
    ]);
    const membership = quote ? selection : null;
    const href = (path: "/auth/login" | "/auth/register") => membership ? membershipHref(path, membership) : path;
    return (
      <section className="account-entry" data-mode={kind}>
        <div className="account-entry-main">
          <div className="account-entry-content">
            <nav className="account-entry-tabs" aria-label="Account access">
              <Link href={href("/auth/login")} aria-current={kind === "login" ? "page" : undefined}>Sign in</Link>
              <Link href={href("/auth/register")} aria-current={kind === "register" ? "page" : undefined}>Create an account</Link>
            </nav>
            <header className="page-heading"><h1>{modes[kind].title}</h1><p>{modes[kind].description}</p></header>
            {quote && <MembershipTotal quote={quote} />}
            <AuthForm key={kind} mode={kind} membership={membership} googleError={googleError} />
            <Link className="access-back" href="/"><ArrowLeft size={16} aria-hidden />Back to directory</Link>
          </div>
        </div>
        <DesktopAccountMap brandName={brand.name} />
      </section>
    );
  }
  return (
    <section className="wrap page form-page auth-recovery">
      <div className="page-heading"><h1>{modes[kind].title}</h1><p>{modes[kind].description}</p></div>
      <div className="panel"><AuthForm key={kind} mode={kind} membership={null} /></div>
    </section>
  );
}
