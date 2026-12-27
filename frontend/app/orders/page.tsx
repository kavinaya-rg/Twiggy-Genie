"use client";
import Link from "next/link";
import { api, inr, Order, words } from "@/lib/api";
import { State, useAuth, useLoad } from "@/components/ui";

function List() {
  const { data, error } = useLoad(() => api<Order[]>("/orders/"));
  if (!data) return <State error={error} />;
  return (
    <div className="mx-auto max-w-2xl space-y-3">
      <h1 className="text-2xl font-bold">Your orders</h1>
      {!data.length && <p>No orders yet. <Link className="underline" href="/genie">Ask Genie for something</Link></p>}
      {data.map((order) => (
        <Link key={order.id} href={`/orders/${order.id}`} className="card flex justify-between gap-4 hover:border-brand">
          <span><b>{order.items.map((i) => `${i.quantity} × ${i.dish_name}`).join(", ")}</b><br />
            <span className="text-sm text-stone-600">Order #{order.id}, {new Date(order.created_at).toLocaleDateString("en-IN")}, {words(order.status)}</span></span>
          <b>{inr(order.total_amount)}</b>
        </Link>
      ))}
    </div>
  );
}

export default function Page() { return useAuth() ? <List /> : null; }
