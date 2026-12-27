"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, Dish, inr, setToken, token } from "@/lib/api";
import { photoFor } from "@/lib/photos";

export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const reload = useCallback(
    () => load().then((d) => { setData(d); setError(""); }).catch((e) => setError(e.message)),
    deps,
  );
  useEffect(() => { reload(); }, [reload]);
  return { data, error, reload };
}

export function useAuth() {
  const router = useRouter();
  const [ok, setOk] = useState(false);
  useEffect(() => { if (token()) setOk(true); else router.replace("/login"); }, [router]);
  return ok;
}

export const State = ({ error }: { error?: string }) =>
  error
    ? <p role="alert" className="card text-red-700">{error}</p>
    : <div aria-label="Loading" className="h-40 animate-pulse rounded-2xl bg-stone-200" />;

export function Photo({ labels, className = "" }: { labels: string[]; className?: string }) {
  const [failed, setFailed] = useState(false);
  const source = photoFor(...labels);
  return (
    <div className={`flex items-center justify-center overflow-hidden bg-rose-50 ${className}`}>
      {source && !failed
        ? <img src={source} alt="" loading="lazy" onError={() => setFailed(true)} className="h-full w-full object-cover" />
        : <span aria-hidden className="text-3xl font-extrabold text-brand/40">{labels[0]?.[0]}</span>}
    </div>
  );
}

const DIET: Record<string, [string, string]> = {
  veg: ["Veg", "text-green-700"], egg: ["Egg", "text-amber-700"], nonveg: ["Non-veg", "text-red-700"],
};

export function DishCard({ dish }: { dish: Dish }) {
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [added, setAdded] = useState(false);
  const [diet, colour] = DIET[dish.veg_type] ?? DIET.nonveg;

  async function add() {
    if (!token()) return router.push("/login");
    try {
      await api("/carts/items", "POST", { dish_id: dish.id, quantity: 1 });
      setAdded(true);
      setMessage("Added.");
    } catch (e) {
      setAdded(false);
      setMessage((e as Error).message);
    }
  }

  return (
    <article className="card flex flex-col overflow-hidden !p-0">
      <Photo labels={[dish.name]} className="h-36" />
      <div className="flex flex-1 flex-col gap-1 p-4">
        <div className="flex justify-between gap-2">
          <h3 className="font-semibold">{dish.name}</h3><span className="rating">{dish.rating} ★</span>
        </div>
        {dish.restaurant_name && <Link href={`/restaurants/${dish.restaurant_id}`} className="text-sm underline">{dish.restaurant_name}, {dish.city}</Link>}
        <p className="text-sm text-stone-600">
          <b className={colour}>{diet}</b>{dish.jain_friendly && ", Jain"} · spice {dish.spice_level}/5 · {dish.eta_minutes ? `${dish.eta_minutes} min delivery` : `${dish.prep_minutes} min prep`}
        </p>
        <p className="text-sm text-stone-600">Allergens: {dish.allergens.map((a) => a.replace("_", " ")).join(", ") || "none listed"}</p>
        <div className="mt-auto flex items-center justify-between pt-2">
          <b className="text-lg">{inr(dish.price)}</b>
          <button className="alt text-brand" onClick={add} aria-label={`Add ${dish.name}`}>Add</button>
        </div>
        <p role="status" className={`text-sm ${added ? "text-green-700" : "text-red-700"}`}>
          {message} {added && <Link className="underline" href="/cart">View cart</Link>}
        </p>
      </div>
    </article>
  );
}

export function Header() {
  const path = usePathname();
  const [signedIn, setSignedIn] = useState(false);
  useEffect(() => setSignedIn(!!token()), [path]);
  const links = [["/genie", "Ask Genie"], ...(signedIn ? [["/orders", "Orders"], ["/cart", "Cart"], ["/profile", "Profile"]] : [["/login", "Sign in"]])];
  return (
    <header className="sticky top-0 z-10 border-b border-rose-100 bg-white">
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3 font-medium">
        <Link href="/" className="mr-auto flex items-center gap-2 text-lg font-extrabold">
          <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-xl text-white">T</span>
          <span>Twiggy <span className="text-brand">Genie</span></span>
        </Link>
        {links.map(([href, label]) => (
          <Link key={href} href={href} aria-current={path === href ? "page" : undefined} className={path === href ? "text-brand" : ""}>{label}</Link>
        ))}
        {signedIn && <button onClick={() => { setToken(null); location.href = "/"; }}>Log out</button>}
      </nav>
    </header>
  );
}
