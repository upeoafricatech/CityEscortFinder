import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { AuthForm, type AuthMode } from "@/components/auth-form";
import { MembershipTotal } from "@/components/membership-total";
import { readMembershipSelection } from "@/lib/membership";
import { readMembershipQuote } from "@/lib/membership-catalog";

const modes: Record<AuthMode, { title: string; description: string }> = {
  register: { title: "Create your account", description: "Start with a private draft and decide later whether to publish." },
  login: { title: "Sign in", description: "Manage your profile and privacy settings." },
  "forgot-password": { title: "Forgot your password?", description: "Request a secure reset link by email." },
  "reset-password": { title: "Choose a new password", description: "Use a strong password unique to this account." },
  verify: { title: "Confirm your email", description: "Confirm the email address used for your account." },
};

export const metadata: Metadata = { title: "Account access", robots: { index: false, follow: false } };

export default async function AuthPage({ params, searchParams }: {
  params: Promise<{ mode: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { mode } = await params;
  if (!Object.hasOwn(modes, mode)) notFound();
  const kind = mode as AuthMode;
  const selection = kind === "login" || kind === "register" ? readMembershipSelection(await searchParams) : null;
  const quote = selection ? await readMembershipQuote(selection) : null;
  return (
    <section className="wrap page form-page">
      <div className="page-heading"><h1>{modes[kind].title}</h1><p>{modes[kind].description}</p></div>
      {quote && <MembershipTotal quote={quote} />}
      <div className="panel"><AuthForm mode={kind} membership={quote ? selection : null} /></div>
    </section>
  );
}
