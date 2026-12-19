import Form from "next/form";
import Link from "next/link";
import { Search, X } from "lucide-react";

export function CollectionSearch({ path, query, label }: { path: string; query: string; label: string }) {
  return <Form className="collection-search" role="search" action={path} key={query} prefetch={false}>
    <input aria-label={label} type="search" name="search" maxLength={80} placeholder={label} defaultValue={query} />
    {query && <Link href={path} aria-label="Clear search"><X size={19} aria-hidden /></Link>}
    <button aria-label="Search"><Search size={21} aria-hidden /></button>
  </Form>;
}

export function collectionParams({ page, search }: Record<string, string | string[] | undefined>) {
  const current = typeof page === "string" && /^\d{1,7}$/.test(page) ? Math.max(1, Number(page)) : 1;
  const query = typeof search === "string" ? search.trim().slice(0, 80) : "";
  function params(value: number) {
    const result = new URLSearchParams({ page: String(value) });
    if (query) result.set("search", query);
    return result.toString();
  }
  return { current, query, params };
}
