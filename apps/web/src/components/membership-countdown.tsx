"use client";

import { useState, useSyncExternalStore, type CSSProperties } from "react";

function subscribeClock(notify: () => void) {
  const timer = window.setInterval(notify, 1000);
  window.addEventListener("focus", notify);
  return () => { window.clearInterval(timer); window.removeEventListener("focus", notify); };
}
const readClock = () => Math.floor(Date.now() / 1000) * 1000;
const serverClock = () => 0;
const idleClock = () => () => {};

const dayMs = 24 * 60 * 60 * 1000;
export const renewalWindow = 3 * dayMs;

function countdownUnits(seconds: number) {
  return [
    ["Days", Math.floor(seconds / 86_400)],
    ["Hours", Math.floor(seconds / 3600) % 24],
    ["Minutes", Math.floor(seconds / 60) % 60],
    ["Seconds", seconds % 60],
  ] as const;
}

export function MembershipCountdown({ remaining, termDays }: { remaining: number; termDays: number }) {
  const seconds = Math.max(0, Math.ceil(remaining / 1000));
  const [tick, setTick] = useState<{ seconds: number; previous: number | null }>({ seconds, previous: null });
  if (tick.seconds !== seconds) {
    setTick({ seconds, previous: tick.seconds === seconds + 1 ? tick.seconds : null });
  }
  const fadeWindow = (Math.max(termDays, 4) - 3) * dayMs;
  const progress = Math.max(0, Math.min(1, 1 - (remaining - renewalWindow) / fadeWindow));
  const tone = progress < 0.5 ? "green" : "amber";
  const mix = Math.round((progress < 0.5 ? progress : progress - 0.5) * 2000) / 10;
  const previousUnits = tick.previous === null ? null : countdownUnits(tick.previous);
  return <dl className="workspace-countdown" role="timer" aria-label="Membership time remaining"
    data-tone={remaining <= renewalWindow ? "red" : tone} style={{ "--countdown-mix": `${mix}%` } as CSSProperties}>
    {countdownUnits(seconds).map(([label, value], index) => {
      const previous = previousUnits?.[index][1];
      const rolling = previous !== undefined && previous !== value;
      return <div key={label}>
        <dt>{label}</dt>
        <dd>
          <span className="countdown-number" key={value} data-rolling={rolling}>
            <span className="countdown-current">{String(value).padStart(2, "0")}</span>
            {rolling && <span className="countdown-previous" aria-hidden="true">{String(previous).padStart(2, "0")}</span>}
          </span>
        </dd>
      </div>;
    })}
  </dl>;
}

export function useMembershipClock(enabled: boolean) {
  return useSyncExternalStore(enabled ? subscribeClock : idleClock, enabled ? readClock : serverClock, serverClock);
}
