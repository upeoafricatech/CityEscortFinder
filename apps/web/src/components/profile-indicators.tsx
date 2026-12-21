import { CirclePlay, Mars, NonBinary, Transgender, UserRound, UsersRound, Venus } from "lucide-react";
import { genders, type Gender } from "@/lib/api";

const symbols = {
  woman: Venus, man: Mars, couple: UsersRound, gay: UsersRound,
  transgender: Transgender, trans_woman: Venus, trans_man: Mars,
  non_binary: NonBinary, another: UserRound,
} satisfies Record<Gender, typeof Venus>;

export function GenderIcon({ gender }: { gender: Gender | "" }) {
  const SymbolIcon = gender && symbols[gender];
  return gender && SymbolIcon ? <span className="card-gender" title={genders[gender]} aria-hidden>
    <SymbolIcon size={17} strokeWidth={2.5} />
  </span> : null;
}

export function ProfileIndicators({ gender = "", hasVideo }: { gender?: Gender | ""; hasVideo?: boolean }) {
  return <>
    {hasVideo && <CirclePlay className="public-directory-card-play" strokeWidth={1.15} aria-hidden />}
    <GenderIcon gender={gender} />
  </>;
}
