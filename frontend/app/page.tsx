"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { allRestaurants, api, Dish } from "@/lib/api";
import { DishCard, Photo, State, useLoad } from "@/components/ui";

const PAGE = 12;

export default function Home() {
  const { data, error } = useLoad(allRestaurants);
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [city, setCity] = useState("");
  const [openOnly, setOpenOnly] = useState(false);
  const [sort, setSort] = useState("rating");
  const [shown, setShown] = useState(PAGE);

  useEffect(() => { const timer = setTimeout(() => setQuery(text.trim()), 300); return () => clearTimeout(timer); }, [text]);
  const dishes = useLoad(
    () => query.length < 2 ? Promise.resolve([] as Dish[])
      : api<Dish[]>(`/dishes/?limit=12&open_only=true&q=${encodeURIComponent(query)}&city=${encodeURIComponent(city)}`),
    [query, city],
  );

  if (!data) return <State error={error} />;
  const options = (key: "cuisine" | "city") => [...new Set(data.map((r) => r[key]))].sort();
  const list = data
    .filter((r) => (!cuisine || r.cuisine === cuisine) && (!city || r.city === city) && (!openOnly || r.is_open)
      && (r.name + r.cuisine).toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => sort === "rating" ? b.rating - a.rating : sort === "price" ? a.price_band - b.price_band : a.name.localeCompare(b.name));

  return (
    <>
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-brand p-6 text-white sm:p-8">
        <div className="max-w-xl">
          <h1 className="text-3xl font-extrabold">Not sure what to eat?</h1>
          <p className="mt-1">Tell Genie your mood, budget and allergies. It finds the dish, and you approve the order.</p>
        </div>
        <Link href="/genie" className="rounded-xl bg-white px-5 py-3 font-bold text-brand">Ask Genie</Link>
      </section>
      <input className="field" aria-label="Search" placeholder="Search biryani, dosa or a restaurant" value={text} onChange={(e) => setText(e.target.value)} />
      <div className="flex gap-2 overflow-x-auto pb-1">
        {["", ...options("cuisine")].map((c) => (
          <button key={c} aria-pressed={c === cuisine} onClick={() => setCuisine(c)} className={`whitespace-nowrap ${c === cuisine ? "btn" : "alt"}`}>{c || "All cuisines"}</button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <select aria-label="City" className="alt" value={city} onChange={(e) => setCity(e.target.value)}>
          <option value="">All cities</option>{options("city").map((c) => <option key={c}>{c}</option>)}
        </select>
        <select aria-label="Sort" className="alt" value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="rating">Top rated</option><option value="price">Lowest price</option><option value="name">Name</option>
        </select>
        <label><input type="checkbox" className="accent-brand" checked={openOnly} onChange={(e) => setOpenOnly(e.target.checked)} /> Open now</label>
      </div>
      {!!dishes.data?.length && <><h2 className="text-xl font-bold">Dishes</h2><div className="grid3">{dishes.data.map((d) => <DishCard key={d.id} dish={d} />)}</div></>}
      <h2 className="text-xl font-bold">{list.length} restaurants</h2>
      <div className="grid3">
        {list.slice(0, shown).map((r) => (
          <Link key={r.id} href={`/restaurants/${r.id}`} className="card overflow-hidden !p-0 hover:border-brand">
            <Photo labels={[r.cuisine]} className="h-32" />
            <div className="p-4">
              <div className="flex justify-between gap-2"><b>{r.name}</b><span className="rating">{r.rating} ★</span></div>
              <p className="text-sm text-stone-600">{r.cuisine}, {r.city}</p>
              <p className="text-sm">{r.is_open ? "Open" : <span className="font-semibold text-red-700">Closed</span>} · {"₹".repeat(r.price_band)}</p>
            </div>
          </Link>
        ))}
      </div>
      {!list.length && <p>No restaurants match. Clear a filter or try another search.</p>}
      {shown < list.length && <button className="alt" onClick={() => setShown(shown + PAGE)}>Show more</button>}
    </>
  );
}
