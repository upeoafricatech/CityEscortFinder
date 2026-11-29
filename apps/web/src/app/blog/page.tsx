import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, BookOpen } from "lucide-react";

export const metadata: Metadata = {
  title: "Our Blog",
  alternates: { canonical: "/blog" },
};

export default function Blog() {
  return <section className="wrap directory-page">
    <header className="page-heading">
      <h1>Our Blog</h1>
    </header>
    <section className="empty-state blog-empty" aria-labelledby="blog-empty-heading">
      <BookOpen size={26} aria-hidden />
      <h2 id="blog-empty-heading">No articles yet</h2>
      <p>New articles will appear here when they’re published.</p>
      <Link className="text-link" href="/discover">Browse the directory <ArrowRight size={16} aria-hidden /></Link>
    </section>
  </section>;
}
