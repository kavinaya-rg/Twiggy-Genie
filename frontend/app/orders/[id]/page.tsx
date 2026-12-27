"use client";
import { useParams } from "next/navigation";
import { api, inr, Order } from "@/lib/api";
import { Tracker } from "@/components/checkout";
import { State, useAuth, useLoad } from "@/components/ui";

function Detail() {
  const { id } = useParams<{ id: string }>();
  const { data: order, error } = useLoad(() => api<Order>(`/orders/${id}`), [id]);
  if (!order) return <State error={error} />;
  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <h1 className="text-2xl font-bold">Order #{order.id}</h1>
      <Tracker id={order.id} />
      <div className="card space-y-1">
        {order.items.map((item) => <p key={item.id}>{item.quantity} × {item.dish_name}, {inr(item.unit_price)} each</p>)}
        <p className="font-bold">Total {inr(order.total_amount)}</p>
        <p className="text-stone-600">Deliver to {order.delivery_address}</p>
      </div>
    </div>
  );
}

export default function Page() { return useAuth() ? <Detail /> : null; }
