import { ArrowRight, Megaphone } from "lucide-react";
import type { Announcement } from "@/lib/api";
import { publicRead } from "@/lib/public-api";

export async function SiteAnnouncements() {
  let items: Announcement[] = [];
  try {
    items = (await publicRead<Announcement[]>("announcements/?audience=site")) ?? [];
  } catch {
    return null;
  }
  if (!items.length) return null;
  return (
    <section className="site-announcements" aria-label="Announcements">
      {items.map((item) => (
        <p key={item.id}>
          <Megaphone size={16} aria-hidden />
          <span><strong>{item.title}</strong> {item.message}</span>
          {item.link ? <a href={item.link}>{item.link_label || "Learn more"} <ArrowRight size={15} aria-hidden /></a> : null}
        </p>
      ))}
    </section>
  );
}
