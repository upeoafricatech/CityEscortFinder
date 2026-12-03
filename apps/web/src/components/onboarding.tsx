"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Building2, Check, Images, MapPin, Pencil, Phone, Plus, ShieldCheck, UserRound } from "lucide-react";
import { ApiError, errorMessage, genders, request, write, type Area, type City, type Draft, type Gender, type LocationCatalog, type MembershipPlan, type OnboardingSetup, type Session } from "@/lib/api";
import { membershipAmount, membershipBenefits, membershipHref, membershipMarkets, type MembershipSelection } from "@/lib/membership";
import { MembershipOptions } from "./membership-options";
import { MembershipPerks, MembershipTierIcon } from "./membership-perks";
import { LocationPicker } from "./location-picker";
import { ListingServices } from "./listing-services";
import { OnboardingMedia } from "./onboarding-media";

type Props = {
  brandName: string;
  catalog: LocationCatalog | null;
  plans: MembershipPlan[];
  preview: boolean;
  initialSelection: MembershipSelection | null;
  edit?: "details" | "listing" | "media";
};

const steps = [0, 6, 1, 2, 3, 4, 5];
const stepLabels = ["Listing type", "Basic information", "Location", "About", "Publication", "Choose a plan", "Country & WhatsApp"];
const sectionIcons = [null, UserRound, MapPin, Pencil, Images, null, Phone];
const orientations = ["Straight", "Gay", "Lesbian", "Bisexual", "Pansexual", "Asexual", "Another orientation", "Prefer not to say"];
const locationLabels = { city: "city or town", location: "location", neighbourhood: "neighbourhood", nearby: "nearby neighbourhood" };
const locationExamples = { city: "e.g. Mombasa", location: "e.g. Bamburi", neighbourhood: "e.g. Kiembeni", nearby: "e.g. Vescon" };
const callingCodes = { KE: "+254", TZ: "+255", UG: "+256", ZA: "+27" };
const genderChoices: Gender[] = ["woman", "man", "couple", "gay", "transgender"];
type Option = { value: string; label: string };
type LocationLevel = keyof typeof locationLabels;
const profileDefaults = {
  display_name: "", gender: "" as Gender | "", show_age: false, city: null as string | null,
  area: null as string | null, introduction: "", generated_introduction: "", publication_consent: false,
  publication_preferences_confirmed: false,
  paused: true,
  contact_phone: "", share_contact: false, declared_age: null as number | null, orientation: "", share_demographics: false,
  services: [] as Draft["services"], meeting_preferences: ["incall", "outcall"] as Draft["meeting_preferences"],
  video_uploads_enabled: false, age_verified_at: null as Draft["age_verified_at"], identity_verified_at: null as Draft["identity_verified_at"],
  nearby_areas: [] as Draft["nearby_areas"], additional_cities: [] as Draft["additional_cities"],
};

export function Onboarding(props: Props) {
  const [state, setState] = useState<{ setup: OnboardingSetup; profile: Draft | null; confirmed: boolean } | "guest" | "error" | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    Promise.all([
      request<Session>("auth/session/", options),
      request<OnboardingSetup>("auth/onboarding/", options),
      request<Draft | null>("profile/me/", options),
    ]).then(([session, setup, profile]) => {
      if (!controller.signal.aborted) setState(session.account
        ? { setup, profile, confirmed: Boolean(session.account.email_verified_at) } : "guest");
    }).catch((error) => {
      if (!controller.signal.aborted) setState(error instanceof ApiError && [401, 403].includes(error.status) ? "guest" : "error");
    });
    return () => controller.abort();
  }, []);

  return (
    <div className="onboarding-shell">
      {state && typeof state === "object" ? <Wizard {...props} {...state} /> : (
        <>
          <header className="onboarding-top">
            <Link className="onboarding-brand" href="/"><MapPin size={20} aria-hidden /> {props.brandName}</Link>
            <Link className="button button-secondary" href="/">Back to directory</Link>
          </header>
          <section className="wrap onboarding-empty">
            <h1>Set up your listing</h1>
            {state === "guest" ? <><p>Sign in to start or resume your private draft.</p><div className="hero-actions">
              <Link className="button button-primary" href={props.initialSelection ? membershipHref("/auth/login", props.initialSelection) : "/auth/login"}>Sign in</Link>
              <Link className="button button-secondary" href={props.initialSelection ? membershipHref("/auth/register", props.initialSelection) : "/auth/register"}>Create an account</Link>
            </div></> : <p role="status">{state === "error" ? "Your draft couldn’t load. Refresh to try again." : "Loading your draft…"}</p>}
          </section>
        </>
      )}
    </div>
  );
}

function Wizard({ brandName, catalog: initialCatalog, plans, preview, initialSelection, edit, setup, profile, confirmed }: Props & {
  setup: OnboardingSetup; profile: Draft | null; confirmed: boolean;
}) {
  const router = useRouter();
  const editStep = profile && setup.kind === "individual" ? edit === "details" ? 3 : edit === "media" ? 4 : null : null;
  const [draft, setDraft] = useState(() => {
    if (editStep !== null) return { ...setup, step: editStep };
    if (edit === "listing" && setup.step === 5) return { ...setup, step: 1 };
    const initialPlan = setup.step === 0 && plans.find((plan) => plan.slug === initialSelection?.plan);
    return initialPlan ? { ...setup, kind: initialPlan.audience } : setup;
  });
  const [furthestStep, setFurthestStep] = useState(Math.max(steps.indexOf(setup.step), editStep === null ? 0 : steps.indexOf(editStep)));
  const [personal, setPersonal] = useState(() => ({
    ...profileDefaults,
    ...profile,
    meeting_preferences: profile && (profile.meeting_preferences.length || profile.services.length)
      ? profile.meeting_preferences : profileDefaults.meeting_preferences,
  }));
  const [publicationChoices, setPublicationChoices] = useState(() => profile?.publication_preferences_confirmed
    ? { consent: profile.publication_consent, showAge: profile.show_age, shareContact: profile.share_contact, visible: !profile.paused }
    : { consent: true, showAge: true, shareContact: true, visible: true });
  const [selection, setSelection] = useState(setup.selected_plan ?? initialSelection);
  const [emailNotice, setEmailNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [catalog, setCatalog] = useState(initialCatalog);
  const [adding, setAdding] = useState<LocationLevel | null>(null);
  const [addingBusy, setAddingBusy] = useState(false);
  const [mediaBusy, setMediaBusy] = useState(false);
  const [servicesBusy, setServicesBusy] = useState(false);
  const blocked = busy || addingBusy || mediaBusy || servicesBusy;
  const [locationNotice, setLocationNotice] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const agency = draft.kind === "organisation";
  const city = catalog?.cities.find(({ id }) => id === (agency ? draft.agency_city : personal.city));
  const phone = agency ? draft.agency_contact_phone || "" : personal.contact_phone;
  const [country, setCountry] = useState(setup.country ?? city?.country ?? Object.keys(callingCodes).find((code) =>
    phone.startsWith(callingCodes[code as keyof typeof callingCodes])) ?? initialSelection?.country ?? "");
  const [openPicker, setOpenPicker] = useState("");
  const orderedCountries = Object.keys(callingCodes).flatMap((code) => catalog?.countries.find((item) => item.code === code) ?? []);
  const countryOptions = orderedCountries.map(({ code, name }) => ({ value: code, label: name }));
  const prefix = callingCodes[country as keyof typeof callingCodes];
  const digits = phone.replace(/[ ()-]/g, "");
  const phoneMatches = !!prefix && digits.startsWith(prefix) && /^[1-9][0-9]{8}$/.test(digits.slice(prefix.length));
  const countryInfo = catalog?.countries.find((item) => item.code === country);
  const cities = catalog?.cities.filter((item) => item.country === country) ?? [];
  const SectionIcon = draft.step === 4 && agency ? ShieldCheck : sectionIcons[draft.step];
  const cityLocations = catalog?.areas.filter((item) => item.city === city?.id && !item.parent) ?? [];
  const savedArea = catalog?.areas.find((item) => item.id === (agency ? draft.agency_area : personal.area));
  const selectedLocation = savedArea?.parent ?? savedArea?.id ?? "";
  const selectedNeighbourhood = savedArea?.parent ? savedArea.id : "";
  const neighbourhoods = catalog?.areas.filter((item) => item.city === city?.id && item.parent === selectedLocation) ?? [];
  const nearbyOptions = catalog?.areas.filter((item) => item.city === city?.id && item.id !== selectedNeighbourhood
    && (item.parent === selectedLocation || personal.nearby_areas.includes(item.id))) ?? [];
  const stepIndex = steps.indexOf(draft.step);
  const [comparisonMarket, setComparisonMarket] = useState<string | null>(null);
  const market = comparisonMarket ?? city?.country ?? country;
  const marketName = membershipMarkets.find(({ code }) => code === market)?.name;
  const comparing = Boolean(city && market !== city.country);
  const rates = plans.flatMap((plan) => plan.audience === draft.kind ? plan.rates
    .filter((rate) => rate.country === market)
    .map((rate) => ({ plan, rate })) : []);
  const durations = [...new Set(rates.map(({ rate }) => rate.duration_days))].sort((a, b) => a - b);
  const [chosenDuration, setDuration] = useState<number | null>(selection?.days ?? null);
  const [comparisonDuration, setComparisonDuration] = useState<number | null>(null);
  const preferredDuration = comparing ? comparisonDuration ?? chosenDuration : chosenDuration;
  const duration = preferredDuration !== null && durations.includes(preferredDuration) ? preferredDuration : durations[0];
  const currentSelection = selection && selection.country === city?.country && plans.some((plan) =>
    plan.slug === selection.plan && plan.audience === draft.kind && plan.rates.some((rate) =>
      rate.country === selection.country && rate.duration_days === selection.days))
    ? selection : null;
  const payableSelection = !comparing && duration === currentSelection?.days ? currentSelection : null;

  useEffect(() => {
    heading.current?.focus();
  }, [draft.step]);

  function update<K extends keyof OnboardingSetup>(field: K, value: OnboardingSetup[K]) {
    setDraft((current) => ({ ...current, [field]: value }));
  }

  function choosePublication(choice: keyof typeof publicationChoices, checked: boolean) {
    setPublicationChoices((previous) => ({ ...previous, [choice]: checked }));
  }

  function changeCity(value: string, cityCountry = catalog?.cities.find((item) => item.id === value)?.country) {
    if (value && cityCountry !== selection?.country) {
      setSelection(null);
    }
    setMessage("");
    if (agency) setDraft((current) => current.agency_city === (value || null) ? current
      : { ...current, agency_city: value || null, agency_area: null });
    else setPersonal((current) => current.city === (value || null)
      ? current : {
        ...current, city: value || null, area: null, nearby_areas: [],
        additional_cities: city?.country === cityCountry ? current.additional_cities.filter((id) => id !== value) : [],
      });
  }

  function changeArea(value: string | null, parent: string | null = null) {
    if (agency) update("agency_area", value);
    else setPersonal((current) => ({ ...current, area: value, nearby_areas: parent === selectedLocation
      ? current.nearby_areas.filter((id) => id !== value) : [] }));
    setMessage("");
  }

  function switchCountry(value: string) {
    if (country === value) return;
    setCountry(value);
    setFurthestStep(steps.indexOf(6));
    if (selection?.country !== value) setSelection(null);
    changeCity("");
    if (agency) update("agency_contact_phone", "");
    else {
      setPersonal((current) => ({ ...current, contact_phone: "", share_contact: false }));
      if (personal.publication_preferences_confirmed) choosePublication("shareContact", false);
    }
    setLocationNotice("");
  }

  function picker(key: string, label: string, placeholder: string, options: Option[], value: string, onChange: (value: string) => void, disabled = false, searchable = false, savedLabel?: string) {
    return <LocationPicker label={label} placeholder={placeholder} options={options} value={value} icon={MapPin}
      open={openPicker === key && !disabled} onOpenChange={(open) => setOpenPicker(open ? key : "")}
      onChange={onChange} disabled={disabled} searchable={searchable} savedLabel={savedLabel} />;
  }

  async function addLocation(level: LocationLevel, name: string) {
    setAddingBusy(true);
    try {
      const result = await write<{ city: City; area: Area | null }>("location-catalog/add/", {
        name,
        country,
        ...(level !== "city" && city ? { city: city.id } : {}),
        ...((level === "neighbourhood" || level === "nearby") ? { parent: selectedLocation } : {}),
      });
      setCatalog((current) => {
        if (!current) return current;
        const { city: addedCity, area } = result;
        return {
          ...current,
          cities: [...current.cities.filter((item) => item.id !== addedCity.id), addedCity]
            .sort((a, b) => a.name.localeCompare(b.name)),
          areas: area ? [...current.areas.filter((item) => item.id !== area.id), area]
            .sort((a, b) => a.name.localeCompare(b.name)) : current.areas,
        };
      });
      if (result.area) {
        const id = result.area.id;
        if (level === "nearby") setPersonal((current) => current.nearby_areas.includes(id)
          || current.nearby_areas.length >= 3 || id === selectedNeighbourhood ? current
          : { ...current, nearby_areas: [...current.nearby_areas, id] });
        else changeArea(id, result.area.parent);
      } else {
        changeCity(result.city.id, result.city.country);
      }
      setLocationNotice(`${result.area?.name ?? result.city.name} is available in the directory.`);
      setAdding(null);
    } finally {
      setAddingBusy(false);
    }
  }

  function selectDuration(days: number) {
    if (comparing) {
      setComparisonDuration(days);
      return;
    }
    setDuration(days);
    if (selection && city) {
      const matching = rates.find(({ plan, rate }) =>
        plan.slug === selection.plan && rate.country === city.country && rate.duration_days === days);
      if (matching) {
        setSelection({ plan: matching.plan.slug, country: matching.rate.country, days });
      } else {
        setSelection(null);
      }
    }
  }

  async function save(target: number, leave = false, checkout = false, confirmPublication = false) {
    if (blocked) return;
    setBusy(true);
    setMessage("");
    try {
      const edit = draft.step;
      if (!agency && ((edit >= 1 && edit <= 3) || edit === 6 || (edit === 4 && confirmPublication))) {
        const patch = edit === 6 ? {
          ...(prefix && (phoneMatches || !phone) ? { contact_phone: phone, phone_country: country } : {}),
          ...(!personal.city ? { city: null, share_contact: false } : {}),
        } : [
          {}, {
            display_name: personal.display_name, gender: personal.gender,
            declared_age: personal.declared_age, orientation: personal.orientation,
            ...(personal.orientation !== profile?.orientation ? { share_demographics: false } : {}),
          },
          { city: personal.city, area: personal.area, nearby_areas: personal.nearby_areas },
          { introduction: personal.introduction, services: personal.services, meeting_preferences: personal.meeting_preferences },
          {
            publication_consent: publicationChoices.consent,
            show_age: publicationChoices.showAge,
            paused: !publicationChoices.visible,
            share_contact: Boolean(personal.contact_phone && publicationChoices.shareContact),
          },
        ][edit];
        const saved = await write<Draft>("profile/me/", patch, "PUT");
        setPersonal(saved);
      }
      const saved = await write<OnboardingSetup>("auth/onboarding/", {
        kind: draft.kind, step: target,
        ...(edit === 6 && country ? { country } : {}),
        ...(agency ? {
          agency_name: draft.agency_name, agency_city: draft.agency_city, agency_area: draft.agency_area,
          ...(edit === 6 && (phoneMatches || !phone) ? { agency_contact_phone: phone } : {}),
          agency_description: draft.agency_description, agency_website: draft.agency_website,
          agency_consent: draft.agency_consent,
        } : {}),
        ...(edit === 5 ? { selection: currentSelection } : {}),
      }, "PUT");
      setDraft(saved);
      if (target !== edit) {
        setAdding(null);
        setOpenPicker("");
        setLocationNotice("");
      }
      setFurthestStep((current) => Math.max(current, steps.indexOf(saved.step)));
      if (checkout && payableSelection) router.push(`${membershipHref("/checkout", payableSelection)}&from=onboarding`);
      else if (leave) router.push("/dashboard");
    } catch (error) {
      if (error instanceof ApiError && error.fields.selection) {
        setSelection(null);
        setMessage("That plan is no longer available. Choose another plan or save your draft.");
      } else {
        setMessage(errorMessage(error));
      }
    } finally {
      setBusy(false);
    }
  }

  function validateStep(step: number) {
    if (step === 6 && !phoneMatches) {
      setMessage(prefix ? `Enter a WhatsApp number starting with ${prefix}, followed by nine digits without the leading zero.` : "Select your country first.");
      return false;
    }
    if (step === 3 && !agency && (!personal.services.length || !personal.meeting_preferences.length)) {
      setMessage(!personal.services.length ? "Select at least one service." : "Choose at least one meeting option.");
      return false;
    }
    if (step === 1 && !(agency ? draft.agency_name : personal.display_name).trim()) {
      setMessage(agency ? "Enter your agency name." : "Enter your display name.");
      return false;
    }
    if (step === 1 && !agency) {
      const message = personal.declared_age === null || !Number.isInteger(personal.declared_age) || personal.declared_age < 18 || personal.declared_age > 120
          ? "Enter your age in years, from 18 to 120."
          : !personal.gender ? "Select your gender."
          : !personal.orientation ? "Select an option for sexual orientation." : "";
      if (message) {
        setMessage(message);
        return false;
      }
    }
    if (step === 2 && !city) {
      setMessage("Choose a city or town to continue.");
      return false;
    }
    if (step === 3 && agency && draft.agency_website.trim() && !draft.agency_website.trim().startsWith("https://")) {
      setMessage("Enter a full https:// website address, or leave it blank.");
      return false;
    }
    return true;
  }

  function next(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (adding || (draft.step === 5 && !payableSelection)) return;
    if (!validateStep(draft.step)) return;
    void save(steps[Math.min(stepIndex + 1, steps.length - 1)], false, draft.step === 5, draft.step === 4);
  }

  function locationEditor(level: LocationLevel) {
    return <LocationEditor
      level={level}
      open={adding === level}
      busy={addingBusy}
      onToggle={() => { setLocationNotice(""); setAdding(adding === level ? null : level); }}
      onAdd={(name) => addLocation(level, name)}
    />;
  }

  return (
    <>
      <header className="onboarding-top">
        <Link className="onboarding-brand" href="/"><MapPin size={20} aria-hidden /> {brandName}</Link>
        <button form="listing-onboarding" type="button" className="button button-secondary" disabled={blocked} onClick={() => void save(draft.step, true)}>Save and exit</button>
      </header>
      <div className="onboarding-layout" data-plan-step={draft.step === 5 || undefined}>
        <nav className="onboarding-timeline" aria-label="Onboarding progress">
          <h2>Your listing</h2>
          <ol>
            {steps.map((step, index) => (
              <li key={step} data-complete={index < stepIndex || undefined} aria-current={step === draft.step ? "step" : undefined}>
                {index <= furthestStep && step !== draft.step ? (
                  <button type="button" disabled={blocked || (!agency && draft.step === 4 && index > stepIndex)} onClick={() => {
                    if (index > stepIndex && !validateStep(draft.step)) return;
                    void save(step);
                  }}>
                    <span className="onboarding-marker" aria-hidden>{index < stepIndex ? <Check size={15} /> : index + 1}</span><span className="onboarding-step-label">{stepLabels[step]}</span>
                  </button>
                ) : (
                  <><span className="onboarding-marker" aria-hidden>{index + 1}</span><span className="onboarding-step-label">{stepLabels[step]}</span></>
                )}
              </li>
            ))}
          </ol>
        </nav>
        <div className="onboarding-main">
          <form id="listing-onboarding" className="onboarding-form" onSubmit={next} noValidate>
            <header>
              <p className="onboarding-step">Step {stepIndex + 1} of {steps.length}</p>
              <h1 ref={heading} tabIndex={-1}>
                {SectionIcon && <SectionIcon size={23} aria-hidden />}
                {draft.step === 0 ? "Set up your listing" : draft.step === 3 && !agency ? "About you" : draft.step === 4 && !agency ? "Media uploads" : stepLabels[draft.step]}
              </h1>
            </header>
            <fieldset className="onboarding-fields" disabled={busy || addingBusy}>
              {draft.step === 0 && <>
                <legend>Who are you setting up a listing for?</legend>
                <div className="onboarding-choices">
                  {([["individual", "Myself", UserRound], ["organisation", "My agency or studio", Building2]] as const).map(([value, label, Icon]) =>
                    <label className="onboarding-choice" key={value}>
                      <input type="radio" name="kind" checked={draft.kind === value} onChange={() => {
                        if (draft.kind === value) return;
                        const previousCity = value === "individual" ? personal.city : draft.agency_city;
                        update("kind", value);
                        setFurthestStep(0);
                        setCountry(catalog?.cities.find((item) => item.id === previousCity)?.country ?? initialSelection?.country ?? "");
                        setSelection(null);
                      }} />
                      <Icon size={23} aria-hidden /> {label}
                    </label>
                  )}
                </div>
              </>}
              {draft.step === 6 && <>
                {picker("country", "Country", "Select a country", countryOptions, country, switchCountry, !catalog)}
                {prefix && <div className="onboarding-reveal">
                  <label><span>WhatsApp number <RequiredMark /></span><input required type="tel" autoComplete="tel" placeholder={`e.g. ${prefix} 712 345 678`} maxLength={24} value={phone} onChange={(event) => {
                    if (agency) update("agency_contact_phone", event.target.value);
                    else setPersonal((current) => ({ ...current, contact_phone: event.target.value }));
                    setMessage("");
                  }} /></label>
                  <p>This number can be used for calls and WhatsApp.</p>
                </div>}
              </>}
              {draft.step === 1 && (agency ? <>
                <label>Agency name<input required placeholder="Enter your agency name" maxLength={120} value={draft.agency_name} onChange={(event) => update("agency_name", event.target.value)} /></label>
              </> : <div className="onboarding-form-grid">
                <label><span>Display name <RequiredMark /></span><input required placeholder="Enter your display name" maxLength={60} value={personal.display_name} onChange={(event) => setPersonal({ ...personal, display_name: event.target.value })} /></label>
                <label><span>Age <RequiredMark /></span><input required type="number" inputMode="numeric" min={18} max={120} placeholder="Enter your age" value={personal.declared_age ?? ""} onChange={(event) => setPersonal({ ...personal, declared_age: event.target.value === "" ? null : event.target.valueAsNumber })} /></label>
                {picker("gender", "Gender", "Select gender", genderChoices.map((value) => ({ value, label: genders[value] })), personal.gender, (value) => setPersonal((current) => ({ ...current, gender: value as Gender })), false, false, personal.gender ? genders[personal.gender] : undefined)}
                <div className="onboarding-full-field">
                  {picker("orientation", "Sexual orientation", "Select sexual orientation", [...orientations, ...(personal.orientation && !orientations.includes(personal.orientation) ? [personal.orientation] : [])].map((value) => ({ value, label: value })), personal.orientation, (value) => setPersonal((current) => ({ ...current, orientation: value })))}
                </div>
              </div>)}
              {draft.step === 2 && <>
                {!catalog && <p role="status">Locations couldn’t load. Save your draft and try again later.</p>}
                {countryInfo ? <p>{countryInfo.name}</p> : <button type="button" className="plain-button" onClick={() => void save(6)}>Select your country</button>}
                {countryInfo && <div className="onboarding-location-field onboarding-reveal">
                  {picker("city", "City or town", cities.length ? "Search for a city or town" : "No cities or towns listed yet", cities.map(({ id, name }) => ({ value: id, label: name })), city?.id ?? "", (value) => { changeCity(value); setLocationNotice(""); }, !cities.length || !!adding, true)}
                  {confirmed && locationEditor("city")}
                </div>}
                {city && <div key={city.id} className="onboarding-location-field onboarding-reveal">
                  {picker("location", "Location within the city", cityLocations.length ? "Select a location" : "No locations listed yet", [{ value: "", label: "Clear location" }, ...cityLocations.map(({ id, name }) => ({ value: id, label: name }))], selectedLocation, (value) => { if (value !== selectedLocation) changeArea(value || null); setLocationNotice(""); }, !cityLocations.length || !!adding, true)}
                  {confirmed && locationEditor("location")}
                </div>}
                {city && selectedLocation && <div key={selectedLocation} className="onboarding-location-field onboarding-reveal">
                  {picker("neighbourhood", "Neighbourhood", neighbourhoods.length ? "Select a neighbourhood" : "No neighbourhoods listed yet", [{ value: "", label: "Clear neighbourhood" }, ...neighbourhoods.map(({ id, name }) => ({ value: id, label: name }))], selectedNeighbourhood, (value) => { changeArea(value || selectedLocation, selectedLocation); setLocationNotice(""); }, !neighbourhoods.length || !!adding, true)}
                  {confirmed && locationEditor("neighbourhood")}
                </div>}
                {!agency && selectedNeighbourhood && (confirmed || nearbyOptions.length > 0) && <div className="onboarding-location-field onboarding-reveal">
                  <details className="onboarding-nearby">
                    <summary>Nearby neighbourhoods (optional)<span>{personal.nearby_areas.length} of 3</span></summary>
                    <div className="onboarding-nearby-options">
                      {nearbyOptions.map(({ id, name }) => {
                        const checked = personal.nearby_areas.includes(id);
                        return <label key={id} className="checkbox-label"><input type="checkbox" checked={checked} disabled={!checked && personal.nearby_areas.length >= 3}
                          onChange={() => setPersonal((current) => ({ ...current, nearby_areas: checked ? current.nearby_areas.filter((item) => item !== id) : [...current.nearby_areas, id] }))} /><span>{name}</span></label>;
                      })}
                      {confirmed && personal.nearby_areas.length < 3 && locationEditor("nearby")}
                    </div>
                  </details>
                </div>}
                {countryInfo && !countryInfo.enabled && (
                  <p role="status">You can save a draft for {countryInfo.name} before listings open.</p>
                )}
                {!confirmed && countryInfo && <p>Missing a place? Confirm your email to add it to the directory.</p>}
                {locationNotice && <p className="onboarding-location-notice" role="status">{locationNotice}</p>}
              </>}
              {draft.step === 3 && (agency ? <>
                <label>About your agency (optional)<textarea placeholder="Briefly introduce your agency or studio" maxLength={280} rows={4} value={draft.agency_description} onChange={(event) => update("agency_description", event.target.value)} /></label>
                <label>Agency website (optional)<input type="url" placeholder="https://example.com" value={draft.agency_website} onChange={(event) => update("agency_website", event.target.value)} /></label>
              </> : <>
                <div className="onboarding-about-field">
                  <textarea aria-label="Introduction (optional)" aria-describedby="about-introduction-hint" placeholder="Tell visitors about yourself, or leave it blank for an automatic introduction." maxLength={500} rows={4} value={personal.introduction} onChange={(event) => setPersonal({ ...personal, introduction: event.target.value })} />
                  <p id="about-introduction-hint">Leave it blank and we’ll write a description from your details. You can edit it later.</p>
                  {!personal.introduction.trim() && personal.generated_introduction && <details>
                    <summary>Preview automatic introduction</summary>
                    <p>{personal.generated_introduction}</p>
                  </details>}
                </div>
                <ListingServices selected={personal.services} meeting={personal.meeting_preferences} confirmed={confirmed} onBusy={setServicesBusy}
                  onSelection={(services) => setPersonal((current) => ({ ...current, services }))}
                  onMeeting={(meeting_preferences) => setPersonal((current) => ({ ...current, meeting_preferences }))} />
              </>)}
              {draft.step === 4 && <>
                {!agency && <>
                  <OnboardingMedia details={personal} confirmed={confirmed} onBusyChange={setMediaBusy} />
                  <h2 className="onboarding-subheading">Publication</h2>
                </>}
                <div className="onboarding-note"><ShieldCheck size={22} aria-hidden /><p>Your draft stays private. Publication requires the applicable verification, content review, your consent and an active membership.</p></div>
                {!agency && <p>Review your choices before selecting Confirm and continue.</p>}
                <label className="checkbox-label">
                  <input type="checkbox" checked={agency ? draft.agency_consent : publicationChoices.consent} onChange={(event) => {
                    if (agency) update("agency_consent", event.target.checked);
                    else choosePublication("consent", event.target.checked);
                  }} /> <span>I agree to publish this listing once it is eligible.</span>
                </label>
                {!agency && <label className="checkbox-label">
                  <input type="checkbox" checked={publicationChoices.showAge} onChange={(event) => choosePublication("showAge", event.target.checked)} /> <span>Show my age after it has been verified.</span>
                </label>}
                {!agency && personal.contact_phone && <label className="checkbox-label">
                  <input type="checkbox" checked={publicationChoices.shareContact} onChange={(event) => choosePublication("shareContact", event.target.checked)} />
                  <span>Show my number for calls and WhatsApp on my public listing.</span>
                </label>}
                {!agency && <label className="checkbox-label">
                  <input type="checkbox" checked={publicationChoices.visible} onChange={(event) => choosePublication("visible", event.target.checked)} /> <span>Allow visibility when eligible.</span>
                </label>}
                {!confirmed && <div className="stack">
                  <p>Confirm your email before submitting a profile for review.</p>
                  <button type="button" className="button button-secondary" onClick={async () => {
                    try { await write("auth/verify/resend/"); setEmailNotice("Confirmation email requested."); }
                    catch (error) { setEmailNotice(errorMessage(error)); }
                  }}>Resend confirmation email</button>
                  {emailNotice && <p role="status">{emailNotice}</p>}
                </div>}
              </>}
              {draft.step === 5 && <>
                <p>{city ? `Choose a placement and how long it runs. Your listing is set up for ${countryInfo?.name ?? city.country}.` : "Add a location to choose a plan for your listing."}</p>
                <MembershipOptions market={market} onMarket={(code) => { setComparisonMarket(code === city?.country ? null : code); setComparisonDuration(null); }}
                  durations={durations} duration={duration} onDuration={selectDuration} />
                {comparing && <p role="status">You’re viewing {marketName} pricing. Switch back to {countryInfo?.name ?? city?.country} to choose a plan for this listing.</p>}
                {preview && rates.length > 0 && <p>Local preview rates. Online payments are in development.</p>}
                {durations.length > 0 ? (
                  <div className="onboarding-plan-grid">
                    {rates.filter(({ rate }) => rate.duration_days === duration).map(({ plan, rate }) => {
                      const selected = payableSelection?.plan === plan.slug;
                      return (
                        <article className="onboarding-plan-card" data-plan={plan.slug} data-selected={selected} data-featured={plan.slug === "vip" && plan.featured} key={plan.slug}>
                          <div className="onboarding-plan-heading">
                            <h2><MembershipTierIcon plan={plan.slug} /> {plan.name}</h2>
                            {plan.slug === "vip" && plan.featured && <span>Most popular</span>}
                          </div>
                          <p className="onboarding-plan-price"><strong>{membershipAmount(rate)}</strong> <span>/ {rate.duration_days} days</span></p>
                          <p>{plan.summary}</p>
                          {!comparing && city && <label className="onboarding-plan-choice">
                            <input type="radio" name="plan" aria-label={`${plan.name} ${membershipAmount(rate)}`} checked={selected}
                              onChange={() => setSelection({ plan: plan.slug, country: rate.country, days: rate.duration_days })} />
                            <span>{selected ? "Selected" : `Select ${plan.name}`}</span>
                          </label>}
                          <ul aria-label={`Included with ${plan.name}`}>
                            {membershipBenefits(plan.slug, agency).map((benefit) => <li key={benefit}><Check size={15} aria-hidden />{benefit}</li>)}
                          </ul>
                          <MembershipPerks plan={plan.slug} preview={preview} />
                        </article>
                      );
                    })}
                  </div>
                ) : <p role="status">{marketName ? `No ${agency ? "agency" : "individual"} rates are available for ${marketName} yet.` : "No rates are available for this listing yet."} You can still save your draft.</p>}
              </>}
            </fieldset>
            {message && <p role="alert" className="field-error">{message}</p>}
            <footer className="onboarding-actions">
              {stepIndex > 0 && <button type="button" className="button button-secondary" disabled={blocked} onClick={() => void save(steps[stepIndex - 1])}><ArrowLeft size={16} aria-hidden /> Back</button>}
              {draft.step === 5 && <button type="button" className="button button-secondary onboarding-save-draft" disabled={blocked} onClick={() => void save(5, true)}>Save as draft</button>}
              <button className="button button-primary" disabled={blocked || !!adding || (draft.step === 5 && !payableSelection)}>
                {busy ? "Saving…" : draft.step === 5 ? "Pay now" : draft.step === 4 && !agency ? "Confirm and continue" : "Continue"} <ArrowRight size={16} aria-hidden />
              </button>
            </footer>
          </form>
        </div>
      </div>
    </>
  );
}

function RequiredMark() {
  return <span className="onboarding-required" aria-hidden>*</span>;
}

function LocationEditor({ level, open, busy, onToggle, onAdd }: {
  level: LocationLevel;
  open: boolean;
  busy: boolean;
  onToggle: () => void;
  onAdd: (name: string) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const label = locationLabels[level];

  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);

  function toggle() {
    setName("");
    setError("");
    onToggle();
  }

  async function add() {
    if (busy || name.trim().length < 2) return;
    setError("");
    try {
      await onAdd(name);
      setName("");
      requestAnimationFrame(() => trigger.current?.focus());
    } catch (failure) {
      setError(errorMessage(failure));
    }
  }

  return <div className="onboarding-location-add">
    <button ref={trigger} type="button" className="onboarding-location-toggle" aria-expanded={open} aria-controls={`add-${level}`} onClick={toggle}>
      <Plus size={16} aria-hidden /> Add a missing {label}
    </button>
    <div id={`add-${level}`} hidden={!open}>
      {open && <div className="onboarding-location-editor">
        <label>
          {label.charAt(0).toUpperCase() + label.slice(1)} name
          <input ref={input} placeholder={locationExamples[level]} maxLength={100} value={name} aria-invalid={!!error} aria-describedby={`add-${level}-hint`}
            onChange={(event) => { setName(event.target.value); setError(""); }}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || event.nativeEvent.isComposing) return;
              event.preventDefault();
              void add();
            }} />
        </label>
        <p id={`add-${level}-hint`}>This name is shared in the directory. Use a public place name.</p>
        {error && <p className="field-error" role="alert">{error}</p>}
        <div className="onboarding-location-actions">
          <button type="button" className="button button-primary" disabled={busy || name.trim().length < 2} onClick={() => void add()}>{busy ? "Adding…" : `Add ${label}`}</button>
          <button type="button" className="button button-secondary" onClick={() => { toggle(); trigger.current?.focus(); }}>Cancel</button>
        </div>
      </div>}
    </div>
  </div>;
}
