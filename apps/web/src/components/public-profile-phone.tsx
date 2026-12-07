"use client";

import { Check, Copy } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { CallIcon } from "@/components/call-icon";

export function PublicProfilePhone({ phone, showIcon = false }: { phone: string; showIcon?: boolean }) {
  const number = useRef<HTMLSpanElement>(null);
  const resetTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const [feedback, setFeedback] = useState<"idle" | "copied" | "manual">("idle");

  useEffect(() => () => clearTimeout(resetTimer.current), []);

  async function copyNumber() {
    try {
      await navigator.clipboard.writeText(phone);
      setFeedback("copied");
      clearTimeout(resetTimer.current);
      resetTimer.current = setTimeout(() => setFeedback("idle"), 2500);
    } catch {
      clearTimeout(resetTimer.current);
      const selection = window.getSelection();
      if (selection && number.current) {
        const range = document.createRange();
        range.selectNodeContents(number.current);
        selection.removeAllRanges();
        selection.addRange(range);
      }
      setFeedback("manual");
    }
  }

  return (
    <div className="public-profile-phone-group">
      <a className="public-profile-call" href={`tel:${phone}`} aria-label={`Call ${phone}`}>
        {showIcon && <CallIcon size={19} />}
        <span ref={number}>{phone}</span>
      </a>
      <button className="public-profile-copy-number" type="button" onClick={() => void copyNumber()}
        aria-label="Copy phone number" title={feedback === "copied" ? "Copied" : "Copy phone number"}>
        {feedback === "copied" ? <Check size={16} aria-hidden /> : <Copy size={16} aria-hidden />}
      </button>
      <span className={feedback === "manual" ? "public-profile-copy-help" : "sr-only"} role="status">
        {feedback === "copied" ? "Phone number copied" : feedback === "manual" ? "Select the number to copy it manually." : ""}
      </span>
    </div>
  );
}
