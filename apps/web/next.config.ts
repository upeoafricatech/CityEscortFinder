import type { NextConfig } from "next";

const headers = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'" },
  { key: "Referrer-Policy", value: "same-origin" },
];

const config: NextConfig = {
  agentRules: false,
  output: "standalone",
  poweredByHeader: false,
  devIndicators: false,
  skipTrailingSlashRedirect: true,
  async redirects() {
    return [
      { source: "/discover/:path*", destination: "/escorts/:path*", permanent: true },
      { source: "/massage-agencies", destination: "/agencies", permanent: true },
    ];
  },
  async rewrites() {
    if (process.env.USE_EXTERNAL_PROXY === "1") return [];
    const target = process.env.API_INTERNAL_URL || "http://127.0.0.1:8000";
    return [
      { source: "/api/:path*", destination: `${target}/api/:path*/` },
      { source: "/health/:path*", destination: `${target}/health/:path*` },
    ];
  },
  async headers() {
    return [
      { source: "/:path*", headers },
      { source: "/sw.js", headers: [
        { key: "Cache-Control", value: "no-cache, no-store, must-revalidate" },
        { key: "Content-Security-Policy", value: "default-src 'self'; script-src 'self'" },
      ] },
      { source: "/auth/:mode(login|register)", headers: [
        { key: "Cross-Origin-Opener-Policy", value: "same-origin-allow-popups" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      ] },
    ];
  },
};
export default config;
