"use client";

import { Share2 } from "lucide-react";
import { useState } from "react";

export function PublicProfileShare({ name, label = "Share this profile" }: { name: string; label?: string }) {
  const [feedback, setFeedback] = useState("");

  async function share() {
    const url = window.location.origin + window.location.pathname;
    setFeedback("");
    try {
      if (navigator.share) {
        await navigator.share({ title: name, url });
      } else {
        await navigator.clipboard.writeText(url);
        setFeedback("Link copied");
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setFeedback("Copy the link from your address bar.");
    }
  }

  return <div className="public-profile-share">
    <button className="public-profile-share-button" type="button" aria-label={label} title="Share" onClick={() => void share()}><Share2 size={18} aria-hidden /></button>
    <span role="status">{feedback}</span>
  </div>;
}
