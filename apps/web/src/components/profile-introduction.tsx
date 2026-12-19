"use client";

import { useId, useState } from "react";

export function ProfileIntroduction({ text }: { text: string }) {
  const [expanded, setExpanded] = useState(false);
  const id = useId();
  const long = text.length > 240 || text.split("\n").length > 5;
  return <>
    <p className="profile-introduction" id={id} data-collapsed={long && !expanded}>{text}</p>
    {long && <button className="intro-toggle" aria-controls={id} aria-expanded={expanded}
      onClick={() => setExpanded(value => !value)}>{expanded ? "Show less" : "Read more"}</button>}
  </>;
}
