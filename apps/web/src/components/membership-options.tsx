"use client";

import { membershipMarkets } from "@/lib/membership";
import "./membership-options.css";

export function MembershipOptions({ market, onMarket, durations, duration, onDuration, markets = membershipMarkets }: {
  market: string;
  markets?: readonly { code: string; name: string; currency: string }[];
  onMarket: (country: string) => void;
  durations: number[];
  duration?: number;
  onDuration: (days: number) => void;
}) {
  return (
    <div className="membership-controls">
      <div className="membership-control">
        <span>Currency</span>
        <div className="membership-switch" role="group" aria-label="Pricing currency">
          {markets.map(({ code, name, currency }) => (
            <button type="button" key={code} aria-label={`${currency} (${name})`} aria-pressed={market === code} onClick={() => onMarket(code)}>{currency}</button>
          ))}
        </div>
      </div>
      <MembershipDurationControl durations={durations} duration={duration} onDuration={onDuration} />
    </div>
  );
}

export function MembershipDurationControl({ durations, duration, onDuration }: {
  durations: number[]; duration?: number; onDuration: (days: number) => void;
}) {
  if (!durations.length) return null;
  return <div className="membership-control">
    <span>Duration</span>
    <div className="membership-switch" role="group" aria-label="Plan duration">
      {durations.map((days) => (
        <button type="button" key={days} aria-pressed={duration === days} onClick={() => onDuration(days)}>{days} days</button>
      ))}
    </div>
  </div>;
}
