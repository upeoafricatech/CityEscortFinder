import { publicRead } from "@/lib/public-api";

type Announcement = {
  id: number;
  title: string;
  message: string;
  link: string;
  link_label: string;
};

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
          <strong>{item.title}</strong>
          <span>{item.message}</span>
          {item.link ? <a href={item.link}>{item.link_label || "Open"}</a> : null}
        </p>
      ))}
    </section>
  );
}
