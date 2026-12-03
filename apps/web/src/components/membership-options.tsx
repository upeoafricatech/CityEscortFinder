"use client";

import { membershipMarkets } from "@/lib/membership";
import "./membership-options.css";

export function MembershipOptions({ market, onMarket, durations, duration, onDuration }: {
  market: string;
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
          {membershipMarkets.map(({ code, name, currency }) => (
            <button type="button" key={code} aria-label={`${currency} (${name})`} aria-pressed={market === code} onClick={() => onMarket(code)}>{currency}</button>
          ))}
        </div>
      </div>
      {durations.length > 0 && (
        <div className="membership-control">
          <span>Duration</span>
          <div className="membership-switch" role="group" aria-label="Plan duration">
            {durations.map((days) => (
              <button type="button" key={days} aria-pressed={duration === days} onClick={() => onDuration(days)}>{days} days</button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
