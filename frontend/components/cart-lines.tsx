"use client";
import { useState } from "react";
import { api, Cart, inr } from "@/lib/api";

/** Editable cart lines, shared by the cart page and the panel beside the chat. */
export function CartLines({ cart, onChange }: { cart: Cart; onChange: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function change(path: string, method: string, body?: unknown) {
    setBusy(true);
    setError("");
    try { await api(path, method, body); } catch (e) { setError((e as Error).message); }
    setBusy(false);
    onChange();
  }

  if (!cart.items.length) return <p className="text-stone-600">Your cart is empty.</p>;
  return (
    <div className="space-y-3">
      {cart.items.map((item) => (
        <div key={item.id} className="flex flex-wrap items-center gap-2">
          <p className="mr-auto min-w-28"><b className="font-semibold">{item.dish_name}</b><br /><span className="text-sm text-stone-600">{inr(item.subtotal)}</span></p>
          <button aria-label={`One less ${item.dish_name}`} className="alt" disabled={busy}
            onClick={() => item.quantity === 1 ? change(`/carts/items/${item.id}`, "DELETE") : change(`/carts/items/${item.id}`, "PATCH", { quantity: item.quantity - 1 })}>−</button>
          <span className="w-6 text-center">{item.quantity}</span>
          <button aria-label={`One more ${item.dish_name}`} className="alt" disabled={busy || item.quantity >= 50}
            onClick={() => change(`/carts/items/${item.id}`, "PATCH", { quantity: item.quantity + 1 })}>+</button>
        </div>
      ))}
      <p className="flex justify-between border-t pt-3 text-lg font-bold"><span>Total</span><span>{inr(cart.total_amount)}</span></p>
      <button className="text-sm underline" disabled={busy} onClick={() => change("/carts/", "DELETE")}>Clear cart</button>
      <p role="alert" className="text-sm text-red-700">{error}</p>
    </div>
  );
}
