"use client";

import { AgencyRosterNote, MembershipPlanCard } from "@/components/membership-plan-card";
import { MembershipDurationControl } from "@/components/membership-options";
import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowRight } from "lucide-react";
import { type Locations, type MembershipPlan, type OnboardingSetup, errorMessage, write } from "@/lib/api";
import { findMembershipOffer, membershipAmount, membershipHref, type MembershipSelection } from "@/lib/membership";

function tierRank(plan: MembershipPlan) {
  const tier = plan.directory_tier ?? plan.slug;
  return tier === "vvip" ? 2 : tier === "vip" ? 1 : 0;
}

export function DashboardMembership({ accountEmail, canUpgrade, plans, market, selection, hasCurrentTerm, renewalDue, paymentAllowed, agency, locations, onUpgraded }: {
  accountEmail: string;
  canUpgrade: boolean;
  plans: MembershipPlan[];
  market: string | null;
  selection: MembershipSelection | null;
  hasCurrentTerm: boolean;
  renewalDue: boolean;
  paymentAllowed: boolean;
  agency: boolean;
  locations: Locations | null;
  onUpgraded: (setup: OnboardingSetup) => void;
}) {
  const audience = agency ? "organisation" : "individual";
  const available = plans.filter((plan) => plan.audience === audience && plan.rates.some((rate) => rate.country === market));
  const durations = [...new Set(available.flatMap((plan) => plan.rates.filter((rate) => rate.country === market).map((rate) => rate.duration_days)))].sort((a, b) => a - b);
  const [requestedDuration, setRequestedDuration] = useState<number>();
  const preferredDuration = requestedDuration ?? selection?.days;
  const duration = preferredDuration && durations.includes(preferredDuration) ? preferredDuration : durations[0];
  const current = selection && selection.country === market ? findMembershipOffer(plans, selection) : null;
  const currentRank = current ? tierRank(current.plan) : -1;
  const offers = available.flatMap((plan) => {
    const rate = plan.rates.find((item) => item.country === market && item.duration_days === duration);
    return rate ? [{ plan, rate }] : [];
  });

  return (
    <div className="workspace-membership">
      <h2 className="workspace-section-title" tabIndex={-1} data-page-title="">Your plan</h2>
      {durations.length > 1 && <MembershipDurationControl durations={durations} duration={duration} onDuration={setRequestedDuration} />}
      {offers.length > 0 ? (
        <div className="onboarding-plan-grid">
          {offers.map(({ plan, rate }) => {
            const selected = current?.plan.slug === plan.slug && current.rate.duration_days === rate.duration_days;
            const rank = tierRank(plan);
            const action = selected
              ? hasCurrentTerm ? renewalDue ? "Renew membership" : "Current plan" : "Review payment"
              : !current ? "Select" : rank > currentRank ? "Upgrade" : rank < currentRank ? "Downgrade" : "Change plan";
            const href = membershipHref("/checkout", { plan: plan.slug, country: rate.country, days: rate.duration_days });
            const canOpenCheckout = paymentAllowed && (!selected || !hasCurrentTerm || renewalDue);
            return (
              <MembershipPlanCard key={plan.slug} plan={plan} rate={rate} selected={selected} heading="h3">
                {!canOpenCheckout ? <p className="onboarding-plan-choice">{selected && hasCurrentTerm ? "Current plan" : "Payment unavailable"}</p> : (
                  <Link className="onboarding-plan-choice" href={href}>{action} <ArrowRight size={16} aria-hidden /></Link>
                )}
              </MembershipPlanCard>
            );
          })}
        </div>
      ) : market ? <p>Membership plans are currently unavailable in your listing’s market.</p>
        : <p><Link className="text-link" href="/onboarding">Add a city</Link> to see membership options for your listing.</p>}
      {canUpgrade && !agency && locations && plans.some((plan) => plan.audience === "organisation" && (!market || plan.rates.some((rate) => rate.country === market))) &&
        <AgencyUpgrade accountEmail={accountEmail} plans={plans} locations={locations} market={market} onUpgraded={onUpgraded} />}
    </div>
  );
}

function AgencyUpgrade({ accountEmail, plans, locations, market, onUpgraded }: {
  accountEmail: string;
  plans: MembershipPlan[];
  locations: Locations | null;
  market: string | null;
  onUpgraded: (setup: OnboardingSetup) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [step, setStep] = useState<"details" | "pay" | "saved">("details");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [cityId, setCityId] = useState("");
  const [updatedSetup, setUpdatedSetup] = useState<OnboardingSetup | null>(null);
  const [amount, setAmount] = useState("");
  const [checkout, setCheckout] = useState("");
  const cities = locations?.cities.filter((city) => !market || city.country === market) ?? [];
  const areas = locations?.areas.filter((area) => area.city === cityId && !area.parent) ?? [];

  function close() {
    dialog.current?.close();
    setStep("details");
    setError("");
  }

  return (
    <section className="agency-upgrade">
      <h2>Upgrade to an agency</h2>
      <button type="button" className="agency-upgrade-action" onClick={() => dialog.current?.showModal()}>Upgrade account</button>
      <dialog ref={dialog} className="agency-dialog" aria-labelledby="agency-upgrade-title"
        onCancel={(event) => { if (pending) event.preventDefault(); }}
        onClose={() => {
          if (updatedSetup) onUpgraded(updatedSetup);
          setStep("details");
          setError("");
        }}>
        <form className="stack" onSubmit={(event) => {
          event.preventDefault();
          if (pending || step === "saved") return;
          const data = new FormData(event.currentTarget);
          if (step === "details") {
            setError("");
            setStep("pay");
            return;
          }
          const city = cities.find((item) => item.id === String(data.get("agency_city") ?? cityId));
          const agencyPlan = plans.find((plan) => plan.audience === "organisation" && plan.rates.some((rate) => rate.country === city?.country));
          const rate = agencyPlan?.rates.find((item) => item.country === city?.country);
          if (!city || !agencyPlan || !rate) {
            setError("An agency plan is not available for that city yet.");
            return;
          }
          const due = membershipAmount(rate);
          const next = { plan: agencyPlan.slug, country: city.country, days: rate.duration_days };
          void (async () => {
            setPending(true);
            setError("");
            try {
              const saved = await write<OnboardingSetup>("auth/onboarding/", {
                kind: "organisation",
                agency_name: data.get("agency_name"),
                agency_description: data.get("agency_description"),
                agency_website: data.get("agency_website") || "",
                agency_contact_phone: data.get("agency_contact_phone") || "",
                agency_city: city.id,
                agency_area: data.get("agency_area") || null,
                agency_consent: true,
                country: city.country,
                selection: next,
              }, "PUT", accountEmail);
              setUpdatedSetup(saved);
              setAmount(due);
              setCheckout(membershipHref("/checkout", next));
              setStep("saved");
            } catch (failure) {
              setError(errorMessage(failure));
            } finally {
              setPending(false);
            }
          })();
        }}>
          <h2 id="agency-upgrade-title">{step === "saved" ? "Agency account" : step === "pay" ? "Agency payment" : "Agency details"}</h2>
          <fieldset className="stack" hidden={step !== "details"} disabled={pending || step === "saved"}>
            <label>Agency name<input name="agency_name" maxLength={120} required /></label>
            <label>Description<textarea name="agency_description" rows={3} maxLength={500} /></label>
            <label>Website<input name="agency_website" type="url" placeholder="https://" /></label>
            <label>WhatsApp<input name="agency_contact_phone" type="tel" autoComplete="tel" placeholder="Include country code" /></label>
            <label>City
              <select name="agency_city" required value={cityId} onChange={(event) => setCityId(event.target.value)} disabled={!locations}>
                <option value="">Choose a city</option>
                {cities.map((city) => <option key={city.id} value={city.id}>{city.name}</option>)}
              </select>
            </label>
            {areas.length > 0 && <label>Area
              <select key={cityId} name="agency_area" defaultValue=""><option value="">Optional</option>{areas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}</select>
            </label>}
          </fieldset>
          {step === "pay" && <>
            <AgencyDue plans={plans} cities={cities} cityId={cityId} />
            <AgencyRosterNote />
            <label className="checkbox-label"><input type="checkbox" name="agency_consent" required /><span>I agree to publish the agency listing once it is eligible.</span></label>
          </>}
          {step === "saved" && <p>This account is now an agency. {amount} is due. Review payment options at checkout.</p>}
          {error && <p className="field-error" role="alert">{error}</p>}
          <div className="hero-actions">
            {step === "pay" && <button type="button" className="button button-secondary" disabled={pending} onClick={() => { setStep("details"); setError(""); }}>Back</button>}
            {step !== "saved" && <button type="button" className="button button-secondary" disabled={pending} onClick={close}>Cancel</button>}
            {step === "details" && <button className="button button-primary">Continue</button>}
            {step === "pay" && <button className="button button-primary" disabled={pending}>{pending ? "Saving…" : "Confirm agency account"}</button>}
            {step === "saved" && <>
              <button type="button" className="button button-secondary" onClick={close}>Close</button>
              <Link className="button button-primary" href={checkout} onClick={close}>Review payment</Link>
            </>}
          </div>
        </form>
      </dialog>
    </section>
  );
}

function AgencyDue({ plans, cities, cityId }: { plans: MembershipPlan[]; cities: { id: string; country: string }[]; cityId: string }) {
  const city = cities.find((item) => item.id === cityId);
  const plan = plans.find((item) => item.audience === "organisation");
  const rate = plan?.rates.find((item) => item.country === city?.country);
  if (!plan || !rate) return <p>An agency plan is not available for that city yet.</p>;
  return <p><strong>{plan.name}</strong> · {membershipAmount(rate)} for {rate.duration_days} days. Confirming switches your account to an agency. Review payment options at checkout.</p>;
}
