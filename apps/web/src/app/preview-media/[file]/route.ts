import { previewEnabled } from "@/lib/individual-preview";

export async function GET(request: Request, {params}: {params: Promise<{file: string}>}) {
  const { file } = await params;
  if (!/^sample-[a-z]+\.(webp|mp4)$/.test(file) || !await previewEnabled()) return new Response(null,{status:404});
  const origin = process.env.API_INTERNAL_URL || "http://127.0.0.1:8000";
  const range = request.headers.get("Range");
  const response = await fetch(`${origin}/internal/local-cards/${file}`, {
    cache: "no-store", redirect: "error", headers: range ? { Range: range } : {},
  });
  const headers = new Headers({ "Cache-Control": "private, no-store", "X-Robots-Tag": "noindex" });
  for (const key of ["Content-Type", "Content-Range", "Accept-Ranges", "Content-Length"]) {
    const value = response.headers.get(key);
    if (value && (response.ok || key === "Content-Range")) headers.set(key, value);
  }
  return new Response(response.ok ? response.body : null, { status: response.status, headers });
}
