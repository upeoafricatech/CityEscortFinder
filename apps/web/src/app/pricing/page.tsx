import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, ChevronDown, CreditCard, FilePenLine, ShieldCheck } from "lucide-react";
import { PricingCatalog } from "@/components/pricing-catalog";
import { readMembershipCatalog } from "@/lib/membership-catalog";
import { brand } from "@/lib/brand";
import "./pricing.css";

export const metadata: Metadata = {
  title: "Advertising",
  description: `Compare advertising plans on ${brand.name} for individual profiles and agencies.`,
  alternates: { canonical: "/pricing" },
};

const steps = [
  { title: "Create your ad", text: "Open a free account. Add your display name, introduction, city and neighbourhood, then save your draft.", icon: FilePenLine },
  { title: "Verify and submit", text: "Complete the age and identity checks, submit your ad for content review and give permission to publish it.", icon: ShieldCheck },
  { title: "Choose a plan and pay", text: "Once self-service checkout is available, confirmed payment will activate eligible ads automatically for the duration you choose.", icon: CreditCard },
];

const questions = [
  { title: "How much does an ad cost?", answer: "Pick a duration to see each plan’s total price. Individual prices vary by plan and market. The Agency Diamond rate is shown separately and covers 30 days." },
  { title: "Where will my ad appear?", answer: "Regular covers standard directory placement in your location. VIP and VVIP have their own directories and appear ahead of standard profiles on the homepage. VVIP appears above VIP. Additional local placement for Prime is planned." },
  { title: "How do I pay for a plan?", answer: "Online checkout is in development. You can create your profile now and save it as a draft while checkout is being built." },
  { title: "When does my ad go live?", answer: "Once checkout is available, a confirmed payment will activate an ad that has passed verification and review, has publication consent, is unpaused and is in an open market." },
  { title: "Can I edit or pause my ad?", answer: "Yes. Open your account to update your profile or pause visibility. Changes to reviewed profile details must be approved again before the updated listing can appear." },
  { title: "What happens when my plan expires?", answer: "Your ad leaves the public directory when its active membership ends. You can still access your saved profile in your account." },
  { title: "How does Agency Diamond work?", answer: "Agency Diamond is a 30-day plan for a business listing. It covers one agency or studio listing with its description, city and optional website link. Contact us about setting up your listing." },
];

export default async function Pricing() {
  const { plans, preview } = await readMembershipCatalog();

  return (
    <div className="advertising">
      <header className="pricing-hero">
        <div className="wrap pricing-hero-inner">
          <h1>Advertise on {brand.name}</h1>
          <p>Get your profile in front of people browsing your city. Choose a plan based on where you want to appear and how long you want your listing to run.</p>
        </div>
      </header>

      <div className="wrap pricing-page">
        <div className="pricing-offers" id="advertising-plans">
          {plans?.length ? <PricingCatalog plans={plans} preview={preview} /> : (
            <section className="empty-state pricing-empty">
              <h2>{plans ? "Advertising plans are coming soon" : "Advertising plans are temporarily unavailable"}</h2>
              <Link className="text-link" href="/contact">Contact support <ArrowRight size={16} aria-hidden /></Link>
            </section>
          )}
        </div>

        <section className="pricing-workflow" id="pricing-steps" aria-labelledby="pricing-steps-title">
          <div className="pricing-section-intro">
            <h2 id="pricing-steps-title">How it works</h2>
            <p>Prepare your ad before choosing a paid plan.</p>
          </div>
          <ol>
            {steps.map(({ title, text, icon: Icon }) => (
              <li key={title}><Icon size={24} aria-hidden /><h3>{title}</h3><p>{text}</p></li>
            ))}
          </ol>
        </section>

        <section className="pricing-faq" aria-labelledby="pricing-faq-title">
          <div className="pricing-section-intro"><h2 id="pricing-faq-title">Advertising FAQ</h2></div>
          <div className="pricing-answers">
            {questions.map(({ title, answer }) => (
              <details key={title}>
                <summary>{title}<ChevronDown size={18} aria-hidden /></summary>
                <p>{answer}</p>
              </details>
            ))}
          </div>
        </section>
        <p className="pricing-fine-print">Plans cover directory visibility for the duration shown. <Link href="/terms">Terms of use</Link> <Link href="/contact">Contact us</Link></p>
      </div>
    </div>
  );
}
