"use client";
import { useEffect, useRef, useState } from "react";
import { api, Cart, stream } from "@/lib/api";
import { CartLines } from "@/components/cart-lines";
import { Approval, Pending, Tracker, useApproval } from "@/components/checkout";
import { useAuth, useLoad } from "@/components/ui";

type Step = { name: string; arguments: Record<string, unknown>; ok?: boolean; error?: string | null };
type Message = { role: "user" | "model"; text: string; steps?: Step[]; orderId?: number };
type GenieEvent =
  | { type: "text"; text: string }
  | { type: "tool_call"; name: string; arguments: Record<string, unknown> }
  | { type: "tool_result"; name: string; ok: boolean; error: string | null }
  | { type: "waiting"; seconds: number }
  | { type: "done"; reply: string; pending_checkout: Pending | null }
  | { type: "error"; message: string };

const IDEAS = ["Something spicy under ₹300 in 30 minutes", "A light dinner for two", "What's in my cart?", "Where is my order?"];
const YES = /^\s*(yes|yes please|yep|yeah|haan|confirm|place it|place the order|go ahead)[\s.!]*$/i;

function Steps({ steps }: { steps: Step[] }) {
  return (
    <ul className="space-y-1 text-sm text-stone-600">
      {steps.map((step, index) => {
        const details = Object.entries(step.arguments).filter(([, v]) => v !== "" && v !== null).map(([k, v]) => `${k.replaceAll("_", " ")}: ${v}`).join(", ");
        return (
          <li key={index}>
            <span className={step.ok === false ? "text-red-700" : "text-green-700"}>{step.ok === undefined ? "…" : step.ok ? "✓" : "✕"}</span>{" "}
            <b className="font-semibold">{step.name.replaceAll("_", " ")}</b> {details}{step.error && <span className="text-red-700"> ({step.error})</span>}
          </li>
        );
      })}
    </ul>
  );
}

/** Genie answers with simple markdown: bold and bullets. */
const Rich = ({ text }: { text: string }) => <>{text.replace(/^(\s*)[*-] /gm, "$1• ").split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <b key={i}>{part}</b> : part))}</>;

function Chat() {
  const cart = useLoad(() => api<Cart>("/carts/"));
  const [chat, setChat] = useState<Message[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const approval = useApproval("/genie/approve", (order) => {
    setChat((c) => [...c, { role: "model", text: `Order #${order.id} is placed.`, orderId: order.id }]);
    cart.reload();
  });

  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [chat, approval.pending, note]);

  const updateReply = (change: (m: Message) => Message) => setChat((c) => [...c.slice(0, -1), change(c[c.length - 1])]);

  function handle(event: GenieEvent) {
    if (event.type !== "waiting") setNote("");
    if (event.type === "text") updateReply((m) => ({ ...m, text: m.text + event.text }));
    if (event.type === "tool_call") updateReply((m) => ({ ...m, steps: [...(m.steps ?? []), { name: event.name, arguments: event.arguments }] }));
    if (event.type === "tool_result") {
      updateReply((m) => ({ ...m, steps: m.steps?.map((s, i, all) => (i === all.findIndex((x) => x.ok === undefined) ? { ...s, ok: event.ok, error: event.error } : s)) }));
      if (/cart/.test(event.name)) cart.reload();
    }
    if (event.type === "waiting") setNote(`Genie is busy. Trying again in ${event.seconds} seconds…`);
    if (event.type === "done") {
      updateReply((m) => ({ ...m, text: event.reply }));
      approval.show(event.pending_checkout);
    }
    if (event.type === "error") throw new Error(event.message);
  }

  async function send(message: string) {
    if (!message.trim() || busy) return;
    setText("");
    setError("");
    if (approval.pending && YES.test(message)) {
      setChat((c) => [...c, { role: "user", text: message }]);
      return approval.approve();
    }
    setBusy(true);
    approval.show(null);
    const before = chat;
    const history = chat.filter((m) => m.text).slice(-20).map((m) => ({ role: m.role, text: m.text.slice(0, 5000) }));
    setChat([...chat, { role: "user", text: message }, { role: "model", text: "" }]);
    try {
      await stream<GenieEvent>("/genie/chat/stream", handle, { method: "POST", body: { message, history } });
    } catch (e) {
      setError((e as Error).message);
      setChat(before);
      setText(message);
    } finally {
      setBusy(false);
      setNote("");
    }
  }

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[1fr_20rem]">
      <section className="space-y-4">
        <h1 className="text-2xl font-bold">What are you craving?</h1>
        {!chat.length && <div className="flex flex-wrap gap-2">{IDEAS.map((idea) => <button key={idea} className="alt" onClick={() => send(idea)}>{idea}</button>)}</div>}
        <div aria-live="polite" className="space-y-3">
          {chat.map((m, i) => m.role === "user"
            ? <p key={i} className="ml-auto w-fit max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-brand px-4 py-2 text-white">{m.text}</p>
            : (
              <div key={i} className="max-w-[92%] space-y-2">
                {!!m.steps?.length && <Steps steps={m.steps} />}
                {m.text && <p data-reply className="w-fit whitespace-pre-wrap rounded-2xl rounded-bl-sm border border-stone-200 bg-white px-4 py-2"><Rich text={m.text.trim()} /></p>}
                {m.orderId && <Tracker id={m.orderId} />}
              </div>
            ))}
          {busy && <p className="animate-pulse text-stone-600">{note || "Genie is working…"}</p>}
        </div>
        <Approval approval={approval} />
        <p role="alert" className="text-red-700">{error}</p>
        <form className="sticky bottom-0 flex gap-2 bg-[#FFFDFB] py-3" onSubmit={(e) => { e.preventDefault(); send(text); }}>
          <input className="field" aria-label="Message Genie" maxLength={5000} value={text} onChange={(e) => setText(e.target.value)} placeholder={approval.pending ? "Say yes to order, or change something" : "Ask for a dish, or change your cart"} />
          <button className="btn" disabled={busy}>Send</button>
        </form>
        <div ref={end} />
      </section>
      <aside className="card space-y-3 lg:sticky lg:top-20" aria-label="Your cart">
        <h2 className="font-bold">Your cart</h2>
        {cart.data ? <CartLines cart={cart.data} onChange={() => { approval.show(null); cart.reload(); }} /> : <p>{cart.error || "Loading…"}</p>}
      </aside>
    </div>
  );
}

export default function Page() { return useAuth() ? <Chat /> : null; }
