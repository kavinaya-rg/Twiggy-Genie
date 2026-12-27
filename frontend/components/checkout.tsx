"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, ApiError, inr, Order, Preview, stream, words } from "@/lib/api";

export type Pending = { confirmation_token: string; preview: Preview };
type Again = { confirmation_token: string; message: string };

/** Sends the user's yes. Resolves to an order, or to a request for a second yes. */
async function confirm(path: string, pending: Pending): Promise<{ order?: Order; again?: Again }> {
  const body = { delivery_address: pending.preview.delivery_address, confirmation_token: pending.confirmation_token };
  try {
    const result = await api<Order & { confirmation_id?: string; message: string }>(path, "POST", body);
    if (result.status === "CONFIRMATION_REQUIRED") {
      return { again: { confirmation_token: result.confirmation_id!, message: result.message } };
    }
    return { order: result };
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) return { again: error.detail as Again };
    throw error;
  }
}

export function useApproval(path: string, onPlaced: (order: Order) => void) {
  const [pending, setPending] = useState<Pending | null>(null);
  const [second, setSecond] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function show(next: Pending | null) {
    setPending(next);
    setSecond(false);
    setError("");
  }

  async function approve() {
    if (!pending || busy) return;
    setBusy(true);
    setError("");
    try {
      const { order, again } = await confirm(path, pending);
      if (again) {
        setPending({ ...pending, confirmation_token: again.confirmation_token });
        setSecond(true);
      } else if (order) {
        show(null);
        onPlaced(order);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return { pending, second, busy, error, show, approve };
}

export function Approval({ approval }: { approval: ReturnType<typeof useApproval> }) {
  const { pending, second, busy, error, show, approve } = approval;
  if (!pending) return null;
  const { preview } = pending;
  return (
    <section className="card space-y-2 border-brand">
      <h2 className="font-bold">Confirm your order from {preview.restaurant_name}</h2>
      {preview.items.map((item) => (
        <p key={item.dish_id} className="flex justify-between gap-3">
          <span>{item.quantity} × {item.dish_name}</span><span>{inr(Number(item.unit_price) * item.quantity)}</span>
        </p>
      ))}
      <p className="flex justify-between border-t pt-2 text-lg font-bold"><span>Total</span><span>{inr(preview.total_amount)}</span></p>
      <p className="text-sm text-stone-600">To {preview.delivery_address}{preview.eta_minutes ? `, in about ${preview.eta_minutes} min` : ""}</p>
      {preview.warnings.map((warning) => <p key={warning} className="text-sm font-semibold text-red-700">{warning}</p>)}
      {second && <p role="alert" className="font-semibold text-red-700">Please confirm once more. Nothing has been ordered yet.</p>}
      <div className="flex gap-2">
        <button className="btn" disabled={busy} onClick={approve}>{busy ? "Placing order…" : second ? "Yes, I'm sure" : "Yes, place order"}</button>
        <button className="alt" disabled={busy} onClick={() => show(null)}>Not now</button>
      </div>
      <p role="alert" className="text-sm text-red-700">{error}</p>
    </section>
  );
}

const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];

/** Live status, pushed by the server. */
export function Tracker({ id }: { id: number }) {
  const [order, setOrder] = useState<Order>();
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    stream<Order>(`/orders/${id}/events`, setOrder, { signal: controller.signal })
      .catch((e) => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [id]);

  if (!order) return <p className="card text-sm">{error || `Loading order #${id}…`}</p>;
  const current = STEPS.indexOf(order.status);
  return (
    <section className="card space-y-3" aria-live="polite">
      <p><Link href={`/orders/${id}`} className="font-bold underline">Order #{id}</Link> · {inr(order.total_amount)} · {words(order.status)}</p>
      {order.status !== "CANCELLED" && (
        <ol className="flex gap-1 text-center text-xs">
          {STEPS.map((step, index) => (
            <li key={step} aria-current={index === current ? "step" : undefined} className={`flex-1 ${index <= current ? "font-semibold text-green-700" : "text-stone-500"}`}>
              <span className={`mb-1 block h-1.5 rounded-full ${index <= current ? "bg-green-700" : "bg-stone-200"}`} />{words(step)}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
