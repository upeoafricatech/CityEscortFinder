import "server-only";

export async function publicRead<T>(path: string): Promise<T | null> {
  return readApi<T>(`/api/v1/${path}`);
}

export async function readPricingPreview<T>(): Promise<T | null> {
  if (process.env.PRICING_PREVIEW !== "1") return null;
  return readApi<T>("/internal/pricing-preview/");
}

async function readApi<T>(path: string): Promise<T | null> {
  const origin = process.env.API_INTERNAL_URL || "http://127.0.0.1:8000";
  const response = await fetch(`${origin}${path}`, {
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Public directory request failed.");
  return response.json();
}
