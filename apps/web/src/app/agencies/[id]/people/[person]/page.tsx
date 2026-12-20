import { notFound, redirect } from "next/navigation";

export default async function Person({ params }: { params: Promise<{ id: string; person: string }> }) {
  const { id, person } = await params;
  if (![id, person].every(value => /^[1-9][0-9]{0,17}$/.test(value))) notFound();
  redirect("/agencies/" + id + "#person-" + person);
}
