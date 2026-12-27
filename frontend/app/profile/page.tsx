"use client";
import { useEffect, useState } from "react";
import { api, Profile } from "@/lib/api";
import { State, useAuth, useLoad } from "@/components/ui";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const DIETS = [["", "No preference set"], ["veg", "Vegetarian"], ["jain", "Jain"], ["eggetarian", "Vegetarian plus egg"], ["nonveg", "Non-vegetarian"]];
const ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "egg", "soy", "shellfish"];

function ProfileForm() {
  const { data, error } = useLoad(() => api<Profile>("/profile"));
  const [profile, setProfile] = useState<Profile>();
  const [message, setMessage] = useState("");
  useEffect(() => setProfile(data), [data]);
  if (!profile) return <State error={error} />;

  const set = (change: Partial<Profile>) => { setProfile({ ...profile, ...change }); setMessage(""); };

  async function save(event: React.FormEvent) {
    event.preventDefault();
    try { await api("/profile", "PUT", profile); setMessage("Saved. Genie will follow this from now on."); }
    catch (e) { setMessage((e as Error).message); }
  }

  return (
    <form onSubmit={save} className="card mx-auto max-w-xl space-y-4">
      <h1 className="text-2xl font-bold">Your food profile</h1>
      <p className="text-stone-600">Twiggy never adds a dish to your cart that breaks your diet or allergies.</p>
      <label className="block font-semibold">Diet
        <select className="field mt-1 font-normal" value={profile.diet ?? ""} onChange={(e) => set({ diet: e.target.value || null })}>
          {DIETS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <fieldset>
        <legend className="font-semibold">Allergies</legend>
        <div className="mt-1 flex flex-wrap gap-x-4 gap-y-2">
          {ALLERGENS.map((a) => (
            <label key={a}><input type="checkbox" className="accent-brand" checked={profile.allergens.includes(a)}
              onChange={(e) => set({ allergens: e.target.checked ? [...profile.allergens, a] : profile.allergens.filter((x) => x !== a) })} /> {a.replace("_", " ")}</label>
          ))}
        </div>
      </fieldset>
      <label className="block font-semibold">City
        <select className="field mt-1 font-normal" value={profile.city} onChange={(e) => set({ city: e.target.value })}>
          <option value="">Choose a city</option>{CITIES.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="block font-semibold">Delivery address
        <textarea className="field mt-1 font-normal" maxLength={500} value={profile.address} onChange={(e) => set({ address: e.target.value })} />
      </label>
      <label className="block font-semibold">Usual budget per order (₹)
        <input className="field mt-1 font-normal" type="number" min={1} max={100000} value={profile.budget ?? ""} onChange={(e) => set({ budget: e.target.value ? Number(e.target.value) : null })} />
      </label>
      <button className="btn">Save profile</button>
      <p role="status">{message}</p>
    </form>
  );
}

export default function Page() { return useAuth() ? <ProfileForm /> : null; }
