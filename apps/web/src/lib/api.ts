export type City = { id: string; name: string; region: string; region_id: number; country: string };
export type Country = { code: string; name: string; currency: string; division_label: string };
export type Area = { id: string; name: string; city: string; parent: string | null; parent_name: string | null };
export type Region = { id: number; name: string; country: string };
export type Locations = { countries: Country[]; cities: City[]; areas: Area[] };
export type LocationCatalog = Omit<Locations, "countries"> & {
  countries: (Country & { enabled: boolean })[];
  regions: Region[];
};
export const genders = {
  woman: "Female",
  man: "Male",
  couple: "Couple",
  gay: "Gay",
  transgender: "Transsexual (Shemale)",
  trans_woman: "Trans woman",
  trans_man: "Trans man",
  non_binary: "Non-binary",
  another: "Another identity",
} as const;
export type Gender = keyof typeof genders;
export type MembershipRate = { country: string; country_name: string; currency: string; duration_days: number; amount: string };
export type MembershipPlan = { slug: string; name: string; audience: "individual" | "organisation"; summary: string; featured: boolean; rates: MembershipRate[] };
export type DirectoryTier = "vip" | "vvip";
export type PublicProfile = { id: string; display_name: string; introduction: string; gender: Gender | ""; directory_tier: DirectoryTier | ""; age: number | null; city: City; area: Area | null; card_photo_id: string | null };
export type ListingService = { id: string; name: string; active: boolean };
export const meetingOptions = { incall: "Incall", outcall: "Outcall" } as const;
export type MeetingPreference = keyof typeof meetingOptions;
export const languageLevels = { basic: "Basic", conversational: "Conversational", fluent: "Fluent", native: "Native" } as const;
export type SpokenLanguage = { name: string; level: keyof typeof languageLevels };
export const availabilityOptions = { weekdays: "Weekdays", weekends: "Weekends", evenings: "Evenings", flexible: "Flexible" } as const;
export type Availability = keyof typeof availabilityOptions;
export type PublicProfileDetail = PublicProfile & {
  contact_phone: string | null;
  services: string[];
  meeting_preferences: MeetingPreference[];
  orientation: string;
  ethnicity: string;
  languages: SpokenLanguage[];
  interests: string[];
  availability: Availability[];
  additional_cities: string[];
  nearby_areas: string[];
  photos: { id: string; kind: "main" | "portfolio" }[];
  videos: { id: string; title: string }[];
};
export type ProfilePage = { count: number; next: string | null; previous: string | null; results: PublicProfile[] };
export type Announcement = { id: number; title: string; message: string; link: string; link_label: string; created_at: string };
export type Account = { email: string; email_verified_at: string | null };
export type Session = { account: Account | null; csrf_token: string; google_available?: boolean };
export type Draft = {
  id: string;
  display_name: string;
  introduction: string;
  generated_introduction: string;
  gender: Gender | "";
  services: string[];
  meeting_preferences: MeetingPreference[];
  contact_phone: string;
  share_contact: boolean;
  declared_age: number | null;
  orientation: string;
  ethnicity: string;
  share_demographics: boolean;
  languages: SpokenLanguage[];
  interests: string[];
  availability: Availability[];
  additional_cities: string[];
  nearby_areas: string[];
  show_age: boolean;
  city: string | null;
  area: string | null;
  publication_consent: boolean;
  publication_preferences_confirmed: boolean;
  paused: boolean;
  age_verified_at: string | null;
  identity_verified_at: string | null;
  moderation_status: "draft" | "pending" | "approved" | "rejected" | "restricted";
  published: boolean;
  active_membership: boolean;
  membership_ends_at: string | null;
  age: number | null;
  publication_ready: boolean;
  directory_tier: DirectoryTier | "";
  card_photo_id: string | null;
  video_uploads_enabled: boolean;
};
export type OnboardingSetup = {
  country: string | null;
  agency_contact_phone: string;
  agency_area: string | null;
  kind: "individual" | "organisation";
  step: number;
  agency_name: string;
  agency_description: string;
  agency_website: string;
  agency_city: string | null;
  agency_consent: boolean;
  selected_plan: { plan: string; country: string; days: number } | null;
};

export class ApiError extends Error {
  constructor(public status: number, public fields: Record<string, unknown>) {
    super(typeof fields.detail === "string" ? fields.detail
      : Object.values(fields).flat().find((value): value is string => typeof value === "string")
        ?? "Check the form and try again.");
  }
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1/${path}`, { cache: "no-store", ...init });
  if (!response.ok) {
    const details = await response.json().catch(() => null);
    throw new ApiError(response.status, details ?? { detail: "The directory is temporarily unavailable." });
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

export async function write<T>(path: string, data: object = {}, method = "POST"): Promise<T> {
  const session = await request<Session>("auth/session/");
  return request<T>(path, {
    method,
    headers: { "Content-Type": "application/json", "X-CSRFToken": session.csrf_token },
    body: JSON.stringify(data),
  });
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "The directory is temporarily unavailable. Try again.";
}
