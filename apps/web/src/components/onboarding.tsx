"use client";

import Image from "next/image";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { AccountEntry } from "./account-entry";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Building2, Check, Images, MapPin, Pencil, Phone, Plus, ShieldCheck, UserRound, X } from "lucide-react";
import { ApiError, checkAccount, errorMessage, genders, languageLevels, listingGenderChoices, request, write, type Account, type AgencyCapacity, type Area, type City, type Draft, type Gender, type LocationCatalog, type MembershipPlan, type OnboardingSetup, type Session, type SpokenLanguage } from "@/lib/api";
import { catalogMarkets, findMembershipOffer, membershipAmount, membershipHref, membershipMarkets, type MembershipSelection } from "@/lib/membership";
import { MembershipOptions } from "./membership-options";
import { MembershipPlanCard } from "./membership-plan-card";
import { LocationPicker } from "./location-picker";
import { ListingServices } from "./listing-services";
import { VerificationChecks } from "./verification-checks";
import { OnboardingMedia } from "./onboarding-media";

type Props = {
  brandName: string;
  brandLogo: string;
  catalog: LocationCatalog | null;
  plans: MembershipPlan[];
  preview: boolean;
  initialSelection: MembershipSelection | null;
  edit?: "details" | "listing" | "media";
};

// Step IDs are persisted. Only their display order changes for agencies.
const individualSteps = [0, 6, 1, 2, 3, 4, 5];
const agencySteps = [0, 6, 1, 2, 3, 5, 4];
const stepLabels = ["Listing type", "Basic information", "Location", "About", "Publication", "Choose a plan", "Country & WhatsApp"];
const sectionIcons = [null, UserRound, MapPin, Pencil, Images, null, Phone];
const orientations = ["Straight", "Gay", "Lesbian", "Bisexual", "Pansexual", "Asexual", "Another orientation", "Prefer not to say"];
const locationLabels = { city: "city or town", location: "location", neighbourhood: "neighbourhood", nearby: "nearby neighbourhood" };
const locationExamples = { city: "e.g. Mombasa", location: "e.g. Bamburi", neighbourhood: "e.g. Kiembeni", nearby: "e.g. Vescon" };
type Option = { value: string; label: string };
type LocationLevel = keyof typeof locationLabels;
const profileDefaults = {
  display_name: "", gender: "" as Gender | "", show_age: false, city: null as string | null,
  area: null as string | null, introduction: "", generated_introduction: "", publication_consent: false,
  publication_preferences_confirmed: false,
  paused: true,
  contact_phone: "", share_contact: false, declared_age: null as number | null, orientation: "", share_demographics: false,
  contact_email: "", share_viber: false,
  services: [] as Draft["services"], meeting_preferences: ["incall", "outcall"] as Draft["meeting_preferences"],
  languages: [] as Draft["languages"],
  photo_uploads_enabled: false, video_uploads_enabled: false, age_verified_at: null as Draft["age_verified_at"], identity_verified_at: null as Draft["identity_verified_at"],
  nearby_areas: [] as Draft["nearby_areas"], additional_cities: [] as Draft["additional_cities"],
};

export function Onboarding(props: Props) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<{ setup: OnboardingSetup; profile: Draft | null; initialAccount: Account } | "guest" | "error" | null>(null);
  const reload = useCallback(() => {
    setState(null);
    setAttempt(value => value + 1);
  }, []);


  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    request<Session>("auth/session/", options).then(async ({ account }) => {
      if (controller.signal.aborted) return;
      if (!account) return setState("guest");
      const [setup, profile] = await Promise.all([
        request<OnboardingSetup>("auth/onboarding/", options),
        request<Draft | null>("profile/me/", options),
      ]);
      if (!controller.signal.aborted) setState({ setup, profile, initialAccount: account });
    }).catch(() => {
      if (!controller.signal.aborted) setState("error");
    });
    return () => controller.abort();
  }, [attempt]);

  if (state === "guest") {
    const offer = props.initialSelection && findMembershipOffer(props.plans, props.initialSelection);
    return <AccountEntry initialMode="register" brandName={props.brandName} onAuthenticated={reload}
      membership={offer ? props.initialSelection : null}
      quote={offer ? { name: offer.plan.name, audience: offer.plan.audience, rate: offer.rate, preview: props.preview } : null} />;
  }

  return (
    <div className="onboarding-shell">
      {state && typeof state === "object" ? <Wizard {...props} {...state} /> : (
        <>
          <header className="onboarding-top">
            <Link className="onboarding-brand" href="/">{props.brandLogo ? <Image unoptimized src={props.brandLogo} width={24} height={24} alt="" style={{objectFit:"contain"}} /> : <MapPin size={20} aria-hidden />} {props.brandName}</Link>
            <Link className="button button-secondary" href="/">Back to directory</Link>
          </header>
          <section className="wrap onboarding-empty">
            <h1>Set up your listing</h1>
            {state === "error" ? <div className="stack">
              <p role="alert">Your draft couldn’t load. Check your connection and try again.</p>
              <button type="button" className="button button-primary" onClick={reload}>Retry</button>
            </div> : <p role="status">Loading your draft…</p>}
          </section>
        </>
      )}
    </div>
  );
}

function Wizard({ brandName, brandLogo, catalog: initialCatalog, plans, preview, initialSelection, edit, setup, profile, initialAccount }: Props & {
  setup: OnboardingSetup; profile: Draft | null; initialAccount: Account;
}) {
  const router = useRouter();
  const [account, setAccount] = useState(initialAccount);
  const confirmed = Boolean(account.email_verified_at);
  const [savedStep, setSavedStep] = useState<number | null>(null);
  const editStep = profile && setup.kind === "individual" ? edit === "details" ? 3 : edit === "media" ? 4 : null : null;
  const [draft, setDraft] = useState(() => {
    if (editStep !== null) return { ...setup, step: editStep };
    if (setup.kind === "organisation" && setup.step === 4) {
      if (edit === "listing" && setup.agency_listing) return { ...setup, step: 1 };
      const saved = setup.selected_plan && findMembershipOffer(plans, setup.selected_plan);
      if (!saved || saved.plan.audience !== setup.kind || saved.rate.country !== setup.country) {
        return { ...setup, step: 5 };
      }
    }
    if (edit === "listing" && setup.step === 5 && setup.kind === "individual") return { ...setup, step: 1 };
    const initialPlan = !setup.listing_kind_locked && setup.step === 0 && plans.find((plan) => plan.slug === initialSelection?.plan);
    return initialPlan ? { ...setup, kind: initialPlan.audience } : setup;
  });
  const agency = draft.kind === "organisation";
  const steps = agency ? agencySteps : individualSteps;
  const [furthestStep, setFurthestStep] = useState(agency ? steps.indexOf(draft.step) : Math.max(steps.indexOf(setup.step), steps.indexOf(draft.step)));
  const [personal, setPersonal] = useState(() => ({
    ...profileDefaults,
    ...profile,
    display_name: profile?.display_name || setup.preferred_name || "",
    meeting_preferences: profile && (profile.meeting_preferences.length || profile.services.length)
      ? profile.meeting_preferences : profileDefaults.meeting_preferences,
  }));
  const [publicationChoices, setPublicationChoices] = useState({
    consent: profile?.publication_consent ?? false,
    shareContact: profile?.share_contact ?? false,
    shareViber: profile?.share_viber ?? false,
  });
  const [selection, setSelection] = useState(setup.selected_plan ?? initialSelection);
  const [rosterSize, setRosterSize] = useState("");
  const [quoteBusy, setQuoteBusy] = useState(false);
  const capacity = agency && draft.capacity && ["requested", "quoted", "accepted"].includes(draft.capacity.status) ? draft.capacity : null;
  const needsQuote = agency && draft.step === 5 && !capacity && rosterSize !== "";
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [catalog, setCatalog] = useState(initialCatalog);
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const [catalogError, setCatalogError] = useState(false);
  const [adding, setAdding] = useState<LocationLevel | null>(null);
  const [addingBusy, setAddingBusy] = useState(false);
  const [mediaBusy, setMediaBusy] = useState(false);
  const [servicesBusy, setServicesBusy] = useState(false);
  const blocked = busy || quoteBusy || addingBusy || mediaBusy || servicesBusy;
  const [locationNotice, setLocationNotice] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const errorNotice = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (message) errorNotice.current?.focus();
  }, [message]);
  const catalogRefresh = useRef<AbortController | null>(null);
  const savedCity = catalog?.cities.find(({ id }) => id === (agency ? draft.agency_city : personal.city));
  const phone = agency ? draft.agency_contact_phone || "" : personal.contact_phone;
  const [country, setCountry] = useState(() => {
    const matchingCountries = initialCatalog?.countries.filter(({ calling_code }) =>
      calling_code && phone.startsWith(calling_code)) ?? [];
    const inferredCountry = matchingCountries.length === 1 ? matchingCountries[0].code : undefined;
    return setup.country ?? savedCity?.country ?? inferredCountry ?? initialSelection?.country ?? "";
  });
  const previousCountries = useRef<Partial<Record<OnboardingSetup["kind"], string>>>({});
  const [openPicker, setOpenPicker] = useState("");
  const countryInfo = catalog?.countries.find((item) => item.code === country);
  const countryOptions = catalog?.countries.map(({ code, name }) => ({ value: code, label: name })) ?? [];
  const prefix = countryInfo?.calling_code;
  const digits = phone.replace(/[ ().-]/g, "");
  const phoneMatches = Boolean(countryInfo) && (digits.startsWith("+")
    ? /^\+[1-9][0-9]{6,14}$/.test(digits) && (!prefix || digits.startsWith(prefix))
    : Boolean(prefix) && /^[0-9]{6,17}$/.test(digits));
  const showPrefix = prefix && (!digits.startsWith("+") || digits.startsWith(prefix));
  const phoneInput = showPrefix && phone.trimStart().startsWith(prefix) ? phone.trimStart().slice(prefix.length).trimStart() : phone;
  const city = savedCity?.country === country ? savedCity : undefined;
  const cities = catalog?.cities.filter((item) => item.country === country) ?? [];
  const cityNameCounts = new Map<string, number>();
  for (const item of cities) cityNameCounts.set(item.name, (cityNameCounts.get(item.name) ?? 0) + 1);
  const cityOptions = cities.map(({ id, name, region }) => ({
    value: id, label: (cityNameCounts.get(name) ?? 0) > 1 ? `${name} · ${region}` : name,
  }));
  const SectionIcon = draft.step === 4 && agency ? ShieldCheck : sectionIcons[draft.step];
  const cityAreas = city ? catalog?.areas.filter((item) => item.city === city.id) ?? [] : [];
  const cityLocations = cityAreas.filter((item) => !item.parent);
  const savedArea = cityAreas.find((item) => item.id === (agency ? draft.agency_area : personal.area));
  const selectedLocation = savedArea?.parent ?? savedArea?.id ?? "";
  const selectedNeighbourhood = savedArea?.parent ? savedArea.id : "";
  const neighbourhoods = cityAreas.filter((item) => item.parent === selectedLocation);
  const nearbyOptions = cityAreas.filter((item) => item.id !== selectedNeighbourhood
    && (item.parent === selectedLocation || personal.nearby_areas.includes(item.id)));
  const nearbyIds = personal.nearby_areas.filter((id) => id !== savedArea?.id && nearbyOptions.some((area) => area.id === id));
  const stepIndex = steps.indexOf(draft.step);
  const [comparisonMarket, setComparisonMarket] = useState<string | null>(null);
  const market = (agency ? null : comparisonMarket) ?? city?.country ?? country;
  const marketName = catalog?.countries.find(({ code }) => code === market)?.name
    ?? membershipMarkets.find(({ code }) => code === market)?.name;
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
  const agencyOffer = agency && currentSelection && findMembershipOffer(plans, currentSelection);

  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [draft.step]);

  useEffect(() => {
    if (draft.step !== 2 && draft.step !== 6) return;
    function refreshCatalog() {
      catalogRefresh.current?.abort();
      const controller = new AbortController();
      catalogRefresh.current = controller;
      request<LocationCatalog>("location-catalog/", { signal: controller.signal }).then((latest) => {
        if (controller.signal.aborted) return;
        setCatalog(latest);
        setCatalogError(false);
      }).catch(() => {
        if (!controller.signal.aborted) setCatalogError(true);
      });
    }
    function onVisibilityChange() {
      if (!document.hidden) refreshCatalog();
    }
    refreshCatalog();
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      catalogRefresh.current?.abort();
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [draft.step, catalogAttempt]);

  function update<K extends keyof OnboardingSetup>(field: K, value: OnboardingSetup[K]) {
    setDraft((current) => ({ ...current, [field]: value }));
  }

  function changeKind(kind: OnboardingSetup["kind"]) {
    if (draft.kind === kind || draft.listing_kind_locked) return;
    previousCountries.current[draft.kind] = country;
    const cityId = kind === "individual" ? personal.city : draft.agency_city;
    const cityCountry = catalog?.cities.find(({ id }) => id === cityId)?.country;
    setCountry(previousCountries.current[kind] ?? cityCountry ?? initialSelection?.country ?? "");
    setRosterSize("");
    update("kind", kind);
    setFurthestStep(0);
    setMessage("");
  }

  function goBack(step: number) {
    setSavedStep(null);
    update("step", step);
    setAdding(null);
    setOpenPicker("");
    setLocationNotice("");
    setMessage("");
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
      setPersonal((current) => ({ ...current, contact_phone: "", share_contact: false, share_viber: false }));
      choosePublication("shareViber", false);
      choosePublication("shareContact", false);
    }
    setLocationNotice("");
  }

  function picker(key: string, label: string, placeholder: string, options: Option[], value: string, onChange: (value: string) => void, disabled = false, searchable = false, savedLabel?: string) {
    return <LocationPicker label={label} placeholder={placeholder} options={options} value={value} icon={MapPin}
      open={openPicker === key && !disabled} onOpenChange={(open) => setOpenPicker(open ? key : "")}
      onChange={onChange} disabled={disabled} searchable={searchable} savedLabel={savedLabel} />;
  }

  async function addLocation(level: LocationLevel, name: string) {
    catalogRefresh.current?.abort();
    setAddingBusy(true);
    try {
      const result = await write<{ city: City; area: Area | null }>("location-catalog/add/", {
        name,
        country,
        ...(level !== "city" && city ? { city: city.id } : {}),
        ...((level === "neighbourhood" || level === "nearby") ? { parent: selectedLocation } : {}),
      }, "POST", account.email);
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
        if (level === "nearby") {
          if (!nearbyIds.includes(id) && nearbyIds.length < 3 && id !== selectedNeighbourhood) {
            setPersonal((current) => ({ ...current, nearby_areas: [...nearbyIds, id] }));
          }
        } else changeArea(id, result.area.parent);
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

  async function updateQuote(action: "request" | "close" | "refresh", offer: MembershipSelection) {
    if (blocked) return;
    setMessage("");
    setQuoteBusy(true);
    try {
      if (action === "refresh") {
        const [session, saved] = await Promise.all([request<Session>("auth/session/"), request<OnboardingSetup>("auth/onboarding/")]);
        checkAccount(session, account.email);
        setDraft((previous) => ({ ...previous, capacity: saved.capacity }));
      } else {
        const body = action === "request"
          ? { selection: offer, capacity_action: { action, requested_limit: Number(rosterSize) } }
          : { capacity_action: { action, request_id: capacity?.id } };
        const saved = await write<OnboardingSetup>("auth/onboarding/", body, "PUT", account.email);
        setDraft(saved);
        setSelection(saved.selected_plan);
        setRosterSize("");
      }
    } catch (error) {
      setMessage(errorMessage(error));
    } finally {
      setQuoteBusy(false);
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
          ...(countryInfo && (phoneMatches || !phone) ? { contact_phone: phone, phone_country: country } : {}),
          ...(!personal.city ? { city: null, share_contact: false } : {}),
        } : [
          {}, {
            display_name: personal.display_name, gender: personal.gender,
            declared_age: personal.declared_age, orientation: personal.orientation,
            ...(personal.orientation !== profile?.orientation ? { share_demographics: false } : {}),
          },
          catalog ? {
            city: city?.id ?? null,
            area: savedArea?.id ?? null,
            nearby_areas: nearbyIds,
          } : {},
          {
            introduction: personal.introduction, services: personal.services, meeting_preferences: personal.meeting_preferences,
            languages: (personal.languages ?? []).filter(({ name }) => name.trim()),
            nationality: personal.nationality ?? "", body_type: personal.body_type ?? "",
            bust_size: personal.bust_size ?? "", share_appearance: personal.share_appearance ?? false,
            ethnicity: personal.ethnicity ?? "", share_demographics: personal.share_demographics,
          },
          {
            publication_consent: publicationChoices.consent,
            ...(publicationChoices.consent && !personal.publication_consent ? { paused: false } : {}),
            share_contact: Boolean(personal.contact_phone && publicationChoices.shareContact),
            share_viber: Boolean(personal.contact_phone && publicationChoices.shareContact && publicationChoices.shareViber),
            contact_email: personal.contact_email ?? "",
          },
        ][edit];
        const saved = await write<Draft>("profile/me/", patch, "PUT", account.email);
        setPersonal(saved);
        if (edit === 6) {
          setPublicationChoices((old) => ({ ...old, shareContact: saved.share_contact, shareViber: saved.share_viber }));
        }
      }
      const saved = await write<OnboardingSetup>("auth/onboarding/", {
        kind: draft.kind, step: target,
        ...(edit === 6 && countryInfo ? { country } : {}),
        ...(agency ? {
          agency_name: draft.agency_name,
          ...(edit === 2 && catalog ? { agency_city: city?.id ?? null, agency_area: savedArea?.id ?? null } : {}),
          ...(edit === 6 && countryInfo && !draft.agency_city ? { agency_city: null, agency_area: null } : {}),
          ...(edit === 6 && (phoneMatches || !phone) ? { agency_contact_phone: phone } : {}),
          ...(edit === 4 && checkout ? { submit_agency: true, selection: currentSelection } : {}),
          agency_description: draft.agency_description, agency_website: draft.agency_website,
          agency_consent: draft.agency_consent,
        } : {}),
        ...(edit === 5 ? { selection: currentSelection } : {}),
      }, "PUT", account.email);
      setSavedStep(edit);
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
        if (agency) goBack(5);
        setMessage("That plan is no longer available. Choose another plan or save your draft.");
      } else {
        setMessage(errorMessage(error));
      }
    } finally {
      setBusy(false);
    }
  }

  function validateStep(step: number) {
    if (needsQuote) {
      setMessage("Request a quote or clear the roster size to use the included 10 places.");
      return false;
    }
    if (agency && (step === 4 || step === 5) && !payableSelection) {
      goBack(5);
      setMessage("Choose an agency plan for your listing’s country before continuing.");
      return false;
    }
    if (step === 4 && agency && (!confirmed || !draft.agency_consent)) {
      setMessage(!confirmed ? "Confirm your email before submitting the agency." : "Give publication consent before submitting the agency.");
      return false;
    }
    if (step === 6 && !phoneMatches) {
      setMessage(!countryInfo ? "Select your country first." : prefix
        ? `Enter a complete WhatsApp number for this country (${prefix}).`
        : "Enter your WhatsApp number in international format, beginning with +.");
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
    void save(steps[Math.min(stepIndex + 1, steps.length - 1)], false, stepIndex === steps.length - 1, draft.step === 4);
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

  const verification = <VerificationChecks account={account} details={draft.step === 4 ? personal : null} agency={agency} disabled={blocked}
    onChange={(current, checks) => {
      setAccount(current);
      if (checks) setPersonal((old) => ({ ...old, ...checks }));
      if (current.email_verified_at && !confirmed) setMessage("");
    }} />;

  return (
    <>
      <header className="onboarding-top">
        <Link className="onboarding-brand" href="/">{brandLogo ? <Image unoptimized src={brandLogo} width={24} height={24} alt="" style={{objectFit:"contain"}} /> : <MapPin size={20} aria-hidden />} {brandName}</Link>
        <button form="listing-onboarding" type="button" className="button button-secondary" disabled={blocked} onClick={() => void save(draft.step, true, false, draft.step === 4)}>Save and exit</button>
      </header>
      <div className="onboarding-layout" data-plan-step={(!agency && draft.step === 5) || undefined}>
        <nav className="onboarding-timeline" aria-label="Onboarding progress">
          <h2>Your listing</h2>
          <ol>
            {steps.map((step, index) => (
              <li key={step} data-complete={index < stepIndex || undefined} aria-current={step === draft.step ? "step" : undefined}>
                {index <= furthestStep && step !== draft.step && (!agency || index <= stepIndex + 1) ? (
                  <button type="button" disabled={blocked || (!agency && draft.step === 4 && index > stepIndex)} onClick={() => {
                    if (index < stepIndex) goBack(step);
                    else if (validateStep(draft.step)) void save(step);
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
              <div className="onboarding-progress">
                <p className="onboarding-step">Step {stepIndex + 1} of {steps.length}</p>
                <span role="status">{savedStep !== null && savedStep !== draft.step && <><Check size={15} aria-hidden /> Previous step saved</>}</span>
              </div>
              <h1 ref={heading} tabIndex={-1}>
                {SectionIcon && <SectionIcon size={23} aria-hidden />}
                {draft.step === 0 ? "Set up your listing" : draft.step === 3 && !agency ? "About you" : draft.step === 4 && !agency ? "Media uploads" : stepLabels[draft.step]}
              </h1>
            </header>
            <fieldset className="onboarding-fields" disabled={busy || addingBusy}>
              {draft.step === 0 && <>
                <legend className="onboarding-guide">Who are you setting up a listing for?</legend>
                <div className="onboarding-choices">
                  {([["individual", "Myself", UserRound], ["organisation", "My agency or studio", Building2]] as const).map(([value, label, Icon]) =>
                    <label className="onboarding-choice" key={value}>
                      <input type="radio" name="kind" checked={draft.kind === value} disabled={draft.listing_kind_locked && draft.kind !== value} onChange={() => changeKind(value)} />
                      <Icon size={23} aria-hidden /> {label}
                    </label>
                  )}
                </div>
                {draft.listing_kind_locked && <p className="onboarding-guide">Your listing already has a type. You can continue editing its details.</p>}
              </>}
              {(draft.step === 6 || draft.step === 2) && !catalog && (catalogError ? <div className="stack">
                <p role="alert">Locations couldn’t load. You can still save your draft.</p>
                <button type="button" className="button button-secondary" onClick={() => {
                  setCatalogError(false);
                  setCatalogAttempt((value) => value + 1);
                }}>Retry locations</button>
              </div> : <p role="status">Loading locations…</p>)}
              {draft.step === 6 && <>
                {picker("country", "Country", "Select a country", countryOptions, country, switchCountry, !catalog, true)}
                {countryInfo && <div className="onboarding-reveal">
                  <label>
                    <span>WhatsApp number <RequiredMark /></span>
                    <span className="onboarding-phone">
                      {showPrefix && <span className="onboarding-phone-prefix" aria-hidden="true">{prefix}</span>}
                      <input required type="tel" autoComplete={showPrefix ? "tel-national" : "tel"} aria-describedby="onboarding-phone-help"
                        placeholder={prefix ? "Phone number" : "Include the international calling code"} maxLength={24} value={phoneInput} onChange={(event) => {
                          if (agency) update("agency_contact_phone", event.target.value);
                          else {
                            setPersonal((current) => ({ ...current, contact_phone: event.target.value }));
                            choosePublication("shareViber", false);
                          }
                          setMessage("");
                        }} />
                    </span>
                  </label>
                  <p id="onboarding-phone-help" className="onboarding-guide">{prefix && <span className="sr-only">Calling code {prefix}. </span>}
                    {prefix ? "Enter your local number or paste the full international number." : "Enter your full international number, including the calling code."}
                  </p>
                </div>}
              </>}
              {draft.step === 1 && (agency ? <>
                <label>Agency name<input required placeholder="Enter your agency name" maxLength={120} value={draft.agency_name} onChange={(event) => update("agency_name", event.target.value)} /></label>
              </> : <div className="onboarding-form-grid">
                <label><span>Display name <RequiredMark /></span><input required placeholder="Enter your display name" maxLength={60} value={personal.display_name} onChange={(event) => setPersonal({ ...personal, display_name: event.target.value })} /></label>
                <label><span>Age <RequiredMark /></span><input required type="number" inputMode="numeric" min={18} max={120} placeholder="Enter your age" value={personal.declared_age ?? ""} onChange={(event) => setPersonal({ ...personal, declared_age: event.target.value === "" ? null : event.target.valueAsNumber })} /></label>
                {picker("gender", "Gender", "Select gender", listingGenderChoices.map((value) => ({ value, label: genders[value] })), personal.gender, (value) => setPersonal((current) => ({ ...current, gender: value as Gender })), false, false, personal.gender ? genders[personal.gender] : undefined)}
                <div className="onboarding-full-field">
                  {picker("orientation", "Sexual orientation", "Select sexual orientation", [...orientations, ...(personal.orientation && !orientations.includes(personal.orientation) ? [personal.orientation] : [])].map((value) => ({ value, label: value })), personal.orientation, (value) => setPersonal((current) => ({ ...current, orientation: value })))}
                </div>
              </div>)}
              {draft.step === 2 && <>
                {countryInfo ? <p>{countryInfo.name}</p> : <button type="button" className="plain-button" onClick={() => goBack(6)}>Select your country</button>}
                {countryInfo && <div className="onboarding-location-field onboarding-reveal">
                  {picker("city", "City or town", cities.length ? "Search for a city or town" : "No cities or towns listed yet", cityOptions, city?.id ?? "", (value) => { changeCity(value); setLocationNotice(""); }, !cities.length || !!adding, true)}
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
                    <summary>Nearby neighbourhoods (optional)<span>{nearbyIds.length} of 3</span></summary>
                    <div className="onboarding-nearby-options">
                      {nearbyOptions.map(({ id, name }) => {
                        const checked = nearbyIds.includes(id);
                        return <label key={id} className="checkbox-label"><input type="checkbox" checked={checked} disabled={!checked && nearbyIds.length >= 3}
                          onChange={() => setPersonal((current) => ({ ...current, nearby_areas: checked ? nearbyIds.filter((item) => item !== id) : [...nearbyIds, id] }))} /><span>{name}</span></label>;
                      })}
                      {confirmed && nearbyIds.length < 3 && locationEditor("nearby")}
                    </div>
                  </details>
                </div>}
                {countryInfo && !countryInfo.enabled && (
                  <p className="onboarding-guide" role="status">You can save a draft for {countryInfo.name} before listings open.</p>
                )}
                {!confirmed && countryInfo && <p className="onboarding-guide">Missing a place? Confirm your email to add it to the directory.</p>}
                {locationNotice && <p className="onboarding-location-notice" role="status">{locationNotice}</p>}
              </>}
              {draft.step === 3 && (agency ? <>
                <label>About your agency (optional)<textarea placeholder="Briefly introduce your agency or studio" maxLength={280} rows={4} value={draft.agency_description} onChange={(event) => update("agency_description", event.target.value)} /></label>
                <label>Agency website (optional)<input type="url" placeholder="https://example.com" value={draft.agency_website} onChange={(event) => update("agency_website", event.target.value)} /></label>
              </> : <>
                <div className="onboarding-about-field">
                  <textarea aria-label="Introduction (optional)" aria-describedby="about-introduction-hint" placeholder="Tell visitors about yourself, or leave it blank for an automatic introduction." maxLength={500} rows={4} value={personal.introduction} onChange={(event) => setPersonal({ ...personal, introduction: event.target.value })} />
                  <p id="about-introduction-hint" className="onboarding-guide">Leave it blank and we’ll write a description from your details. You can edit it later.</p>
                  {!personal.introduction.trim() && personal.generated_introduction && <details>
                    <summary>Preview automatic introduction</summary>
                    <p>{personal.generated_introduction}</p>
                  </details>}
                </div>
                <details className="onboarding-nearby onboarding-optional-details">
                  <summary>Languages and profile details <span>Optional</span></summary>
                  <div className="onboarding-optional-content">
                    <section aria-labelledby="onboarding-languages">
                      <h2 id="onboarding-languages">Languages spoken</h2>
                      <p className="onboarding-guide">Added languages appear on your published profile after review.</p>
                      {(personal.languages ?? []).map(({ name, level }, index) => (
                        <div className="onboarding-language-row" key={index}>
                          <label>Language {index + 1}<input value={name} maxLength={40} onChange={(event) => {
                            const name = event.target.value;
                            setPersonal((current) => ({ ...current, languages: current.languages.map((language, i) => i === index ? { ...language, name } : language) }));
                          }} /></label>
                          <label>Proficiency<select value={level} onChange={(event) => {
                            const level = event.target.value as SpokenLanguage["level"];
                            setPersonal((current) => ({ ...current, languages: current.languages.map((language, i) => i === index ? { ...language, level } : language) }));
                          }}>{Object.entries(languageLevels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
                          <button type="button" className="button button-secondary" aria-label={`Remove language ${index + 1}`}
                            onClick={() => setPersonal((current) => ({ ...current, languages: current.languages.filter((_, i) => i !== index) }))}>
                            <X size={17} aria-hidden />
                          </button>
                        </div>
                      ))}
                      <button type="button" className="button button-secondary" disabled={(personal.languages?.length ?? 0) >= 8}
                        onClick={() => setPersonal((current) => ({ ...current, languages: [...(current.languages ?? []), { name: "", level: "conversational" }] }))}>
                        <Plus size={16} aria-hidden /> Add language
                      </button>
                    </section>
                    <section aria-labelledby="onboarding-appearance">
                      <h2 id="onboarding-appearance">Personal details</h2>
                      <div className="onboarding-form-grid">
                        <label>Nationality<input value={personal.nationality ?? ""} maxLength={60} onChange={(event) => setPersonal({ ...personal, nationality: event.target.value })} /></label>
                        <label>Body type<input value={personal.body_type ?? ""} maxLength={60} onChange={(event) => setPersonal({ ...personal, body_type: event.target.value })} /></label>
                        <label>Bust size<input value={personal.bust_size ?? ""} maxLength={40} onChange={(event) => setPersonal({ ...personal, bust_size: event.target.value })} /></label>
                      </div>
                      <label className="checkbox-label"><input type="checkbox" checked={personal.share_appearance ?? false}
                        onChange={(event) => setPersonal({ ...personal, share_appearance: event.target.checked })} /> Show these details on my public profile</label>
                      <label>Ethnicity<input value={personal.ethnicity ?? ""} maxLength={60} onChange={(event) => setPersonal({ ...personal, ethnicity: event.target.value })} /></label>
                      <label className="checkbox-label"><input type="checkbox" checked={personal.share_demographics}
                        onChange={(event) => setPersonal({ ...personal, share_demographics: event.target.checked })} /> Show my ethnicity and orientation on my public profile</label>
                    </section>
                  </div>
                </details>
                <ListingServices accountEmail={account.email} selected={personal.services} meeting={personal.meeting_preferences} confirmed={confirmed} onBusy={setServicesBusy}
                  onSelection={(services) => setPersonal((current) => ({ ...current, services }))}
                  onMeeting={(meeting_preferences) => setPersonal((current) => ({ ...current, meeting_preferences }))} />
              </>)}
              {!initialAccount.email_verified_at && [0, 2, 3].includes(draft.step) && (confirmed
                ? <p role="status" className="success-text">Email confirmed.</p>
                : <details className="onboarding-email">
                  <summary>Confirm your email before review</summary>
                  {verification}
                </details>)}
              {draft.step === 4 && <>
                {verification}
                {!agency && <>
                  <OnboardingMedia accountEmail={account.email} details={personal} confirmed={confirmed} onBusyChange={setMediaBusy} />
                  <h2 className="onboarding-subheading">Publication</h2>
                </>}
                {agency && <section className="onboarding-agency-preview" aria-label="Agency listing preview">
                  <Building2 size={20} aria-hidden />
                  <div>
                    <h2>{draft.agency_name || "Agency listing"}</h2>
                    {agencyOffer && <p><strong>{agencyOffer.plan.name}</strong> · {membershipAmount(agencyOffer.rate)} for {agencyOffer.rate.duration_days} days</p>}
                    {city && <p>{[savedArea?.name, city.name, countryInfo?.name].filter(Boolean).join(", ")}</p>}
                    {capacity && <p><RosterStatus capacity={capacity} /></p>}
                    {draft.agency_description && <p>{draft.agency_description}</p>}
                    {draft.agency_website && <p>{draft.agency_website}</p>}
                  </div>
                </section>}
                <div className="onboarding-note"><ShieldCheck size={22} aria-hidden /><p className="onboarding-guide">
                  {agency ? "Your agency can go live after review, active membership and an open market. Add people directly in your agency workspace. All enquiries go through your agency." : "Your draft stays private. Your listing can go live after review once your membership is active and your market is open."}
                </p></div>
                <label className="checkbox-label">
                  <input type="checkbox" checked={agency ? draft.agency_consent : publicationChoices.consent} onChange={(event) => {
                    if (agency) update("agency_consent", event.target.checked);
                    else choosePublication("consent", event.target.checked);
                  }} /> <span>I agree to publish this listing once it is eligible.</span>
                </label>
                {!agency && personal.contact_phone && <label className="checkbox-label">
                  <input type="checkbox" checked={publicationChoices.shareContact} onChange={(event) => choosePublication("shareContact", event.target.checked)} />
                  <span>Show my number for calls and WhatsApp on my public listing.</span>
                </label>}
                {!agency && personal.contact_phone && publicationChoices.shareContact && <label className="checkbox-label">
                  <input type="checkbox" checked={publicationChoices.shareViber} onChange={(event) => choosePublication("shareViber", event.target.checked)} />
                  <span>Show Viber for this number. Requires a Viber Business account.</span>
                </label>}
                {!agency && <div>
                  <label htmlFor="onboarding-contact-email">Public contact email (optional)</label>
                  <input id="onboarding-contact-email" type="email" maxLength={254} value={personal.contact_email ?? ""}
                    aria-describedby="onboarding-contact-email-help"
                    onChange={(event) => setPersonal((current) => ({ ...current, contact_email: event.target.value }))} />
                  <p id="onboarding-contact-email-help" className="onboarding-guide">Enter an address you want visitors to see on your listing.</p>
                </div>}
              </>}
              {draft.step === 5 && <>
                <p className="onboarding-guide">{!city ? "Add a location to choose a plan for your listing." : agency
                  ? `Monthly agency plan for ${countryInfo?.name ?? city.country}.`
                  : `Choose a placement and how long it runs. Your listing is set up for ${countryInfo?.name ?? city.country}.`}</p>
                {!agency && <MembershipOptions markets={catalogMarkets(plans)} market={market} onMarket={(code) => { setComparisonMarket(code === city?.country ? null : code); setComparisonDuration(null); }}
                  durations={durations} duration={duration} onDuration={selectDuration} />}
                {comparing && <p role="status">You’re viewing {marketName} pricing. Switch back to {countryInfo?.name ?? city?.country} to choose a plan for this listing.</p>}
                {preview && rates.length > 0 && <p className="onboarding-guide">Local preview rates. Online payments are in development.</p>}
                {durations.length > 0 ? (
                  <div className="onboarding-plan-grid">
                    {rates.filter(({ rate }) => rate.duration_days === duration).map(({ plan, rate }) => {
                      const selected = payableSelection?.plan === plan.slug;
                      const offer = { plan: plan.slug, country: rate.country, days: rate.duration_days };
                      return (
                        <MembershipPlanCard key={plan.slug} plan={plan} rate={rate} selected={selected}
                          roster={agency && city && <RosterPricing capacity={capacity} size={rosterSize}
                            onSize={(value) => { setRosterSize(value); setMessage(""); if (value) setSelection(offer); }}
                            onAction={(action) => void updateQuote(action, offer)} busy={quoteBusy} />}
                        >
                          {!comparing && city && <label className="onboarding-plan-choice">
                            <input type="radio" name="plan" aria-label={`${plan.name} ${membershipAmount(rate)}`} checked={selected}
                              onChange={() => setSelection(offer)} />
                            <span>{selected ? "Selected" : `Select ${plan.name}`}</span>
                          </label>}
                        </MembershipPlanCard>
                      );
                    })}
                  </div>
                ) : <p role="status">{marketName ? `No ${agency ? "agency" : "individual"} rates are available for ${marketName} yet.` : "No rates are available for this listing yet."} You can still save your draft.</p>}
              </>}
            </fieldset>
            {message && <p role="alert" tabIndex={-1} ref={errorNotice} className="field-error">{message}</p>}
            <footer className="onboarding-actions">
              {stepIndex > 0 && <button type="button" className="button button-secondary" disabled={blocked} onClick={() => goBack(steps[stepIndex - 1])}><ArrowLeft size={16} aria-hidden /> Back</button>}
              {!agency && draft.step === 5 && <button type="button" className="button button-secondary onboarding-save-draft" disabled={blocked} onClick={() => void save(5, true)}>Save as draft</button>}
              <button className="button button-primary" disabled={blocked || !!adding || needsQuote || (draft.step === 5 && !payableSelection)}>
                {busy ? "Saving…" : draft.step === 5 && !agency ? "Pay now" : draft.step === 4 ? agency ? "Submit for review" : "Confirm and continue" : "Continue"} <ArrowRight size={16} aria-hidden />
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
        <p id={`add-${level}-hint`} className="onboarding-guide">This name is shared in the directory. Use a public place name.</p>
        {error && <p className="field-error" role="alert">{error}</p>}
        <div className="onboarding-location-actions">
          <button type="button" className="button button-primary" disabled={busy || name.trim().length < 2} onClick={() => void add()}>{busy ? "Adding…" : `Add ${label}`}</button>
          <button type="button" className="button button-secondary" onClick={() => { toggle(); trigger.current?.focus(); }}>Cancel</button>
        </div>
      </div>}
    </div>
  </div>;
}


function RosterStatus({ capacity }: { capacity: AgencyCapacity }) {
  const amount = capacity.quoted_amount && membershipAmount({ currency: capacity.currency, amount: capacity.quoted_amount });
  return <>
    <strong>{capacity.requested_limit} escorts</strong> · {amount
      ? `${amount} extra${capacity.status === "accepted" ? " · Accepted" : ""}`
      : "Quote requested"}
  </>;
}

function RosterPricing({ capacity, size, busy, onSize, onAction }: {
  capacity: AgencyCapacity | null;
  size: string;
  busy: boolean;
  onSize: (value: string) => void;
  onAction: (action: "request" | "refresh" | "close") => void;
}) {
  const valid = /^\d+$/.test(size) && Number(size) > 10 && Number(size) <= 32767;
  return <section className="agency-roster-note roster-pricing" aria-label="Custom roster pricing">
    {capacity ? <>
      <div role="status"><RosterStatus capacity={capacity} /></div>
      <span>{capacity.status === "requested"
        ? "You can continue while the team prepares your quote. Review it here or in your agency workspace after submission."
        : "The quote covers extra places only. Manage it in your agency workspace after submission."}</span>
      <div className="roster-pricing-actions">
        <button type="button" onClick={() => onAction("refresh")}>{busy ? "Please wait…" : "Check status"}</button>
        {capacity.status !== "accepted" && <button type="button" onClick={() => onAction("close")}>Cancel request</button>}
      </div>
    </> : <>
      <strong>More than 10 escorts?</strong>
      <span id="roster-pricing-help">Enter your total, including the 10 places in Diamond. We’ll quote the extra cost separately.</span>
      <div className="roster-pricing-actions">
        <label>Total escorts
          <input type="text" inputMode="numeric" placeholder="11 or more" value={size}
            onChange={(event) => onSize(event.target.value)}
            aria-invalid={Boolean(size && !valid)} aria-describedby="roster-pricing-help roster-pricing-error"
            onKeyDown={(event) => {
              if (event.key === "Enter") { event.preventDefault(); if (valid && !busy) onAction("request"); }
            }} />
        </label>
        <button type="button" disabled={!valid || busy} onClick={() => onAction("request")}>{busy ? "Sending…" : "Request quote"}</button>
      </div>
      <span id="roster-pricing-error" role="status">{size && !valid ? "Enter a whole number from 11 to 32,767 or clear the field for 10 places." : ""}</span>
    </>}
  </section>;
}
