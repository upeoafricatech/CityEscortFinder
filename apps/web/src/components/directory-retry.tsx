"use client";

import { RefreshCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition } from "react";

export function DirectoryRetry({ message }: { message: string }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  return <div className="directory-retry" role="status">
    <p>{message}</p>
    <button className="button button-secondary" disabled={pending} onClick={() => start(() => router.refresh())}>
      <RefreshCw size={16} aria-hidden />{pending ? "Retrying…" : "Try again"}
    </button>
  </div>;
}
