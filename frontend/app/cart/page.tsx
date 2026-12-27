"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Cart, Preview, Profile } from "@/lib/api";
import { CartLines } from "@/components/cart-lines";
import { Approval, Tracker, useApproval } from "@/components/checkout";
import { State, useAuth, useLoad } from "@/components/ui";

function CartView() {
  const { data: cart, error, reload } = useLoad(() => api<Cart>("/carts/"));
  const [address, setAddress] = useState("");
  const [message, setMessage] = useState("");
  const [placed, setPlaced] = useState<number>();
  const approval = useApproval("/orders/checkout", (order) => { setPlaced(order.id); reload(); });

  useEffect(() => { api<Profile>("/profile").then((p) => setAddress(p.address)).catch(() => {}); }, []);

  async function preview(event: React.FormEvent) {
    event.preventDefault();
    setMessage("");
    try {
      const { confirmation_token, ...details } = await api<Preview & { confirmation_token: string }>("/orders/prepare", "POST", { delivery_address: address });
      approval.show({ confirmation_token, preview: details });
    } catch (e) { setMessage((e as Error).message); }
  }

  if (!cart) return <State error={error} />;
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1 className="text-2xl font-bold">Your cart</h1>
      {placed && <Tracker id={placed} />}
      <div className="card">
        <CartLines cart={cart} onChange={() => { approval.show(null); reload(); }} />
        {!cart.items.length && <Link className="underline" href="/">Browse restaurants</Link>}
      </div>
      {!!cart.items.length && !approval.pending && (
        <form className="card space-y-3" onSubmit={preview}>
          <label className="block font-semibold">Delivery address
            <textarea className="field mt-1 font-normal" required minLength={5} maxLength={500} value={address} onChange={(e) => setAddress(e.target.value)} />
          </label>
          <button className="btn">Preview order</button>
        </form>
      )}
      <p role="alert" className="text-red-700">{message}</p>
      <Approval approval={approval} />
    </div>
  );
}

export default function Page() { return useAuth() ? <CartView /> : null; }
