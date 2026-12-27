export type Restaurant = {
  id: string; name: string; city: string; cuisine: string; description: string;
  rating: number; open_hours: string; is_open: boolean; price_band: number;
};
export type Dish = {
  id: string; restaurant_id: string; name: string; veg_type: string; jain_friendly: boolean;
  spice_level: number; allergens: string[]; price: number; prep_minutes: number; rating: number;
  restaurant_name?: string; city?: string; is_open?: boolean; eta_minutes?: number | null;
};
export type Line = { id: number; dish_id: string; dish_name: string; quantity: number; unit_price: string };
export type Cart = { restaurant_id: string | null; items: (Line & { subtotal: string })[]; total_amount: string };
export type Order = {
  id: number; restaurant_id: string; status: string; total_amount: string;
  delivery_address: string; created_at: string; items: Line[];
};
export type Preview = {
  restaurant_name: string; delivery_address: string; items: Omit<Line, "id">[];
  total_amount: string; eta_minutes: number | null; warnings: string[];
};
export type Profile = {
  address: string; city: string; diet: string | null; allergens: string[]; budget: number | null;
};

const BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(message: string, public status: number, public detail: unknown) {
    super(message);
  }
}

export const token = () => (typeof window === "undefined" ? null : sessionStorage.getItem("tg_token"));

export function setToken(value: string | null) {
  if (value) sessionStorage.setItem("tg_token", value);
  else sessionStorage.removeItem("tg_token");
}

async function request(path: string, method: string, body?: unknown, signal?: AbortSignal) {
  const saved = token();
  const response = await fetch(BASE + path, {
    method,
    signal,
    headers: { "Content-Type": "application/json", ...(saved ? { Authorization: `Bearer ${saved}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.ok) return response;

  if (response.status === 401 && !path.startsWith("/auth/")) {
    setToken(null);
    location.href = "/login";
  }
  const detail = (await response.json().catch(() => null))?.detail;
  const message = typeof detail === "string" ? detail : detail?.message;
  throw new ApiError(message ?? "Request failed. Check your input and try again.", response.status, detail);
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  return (await request(path, method, body)).json();
}

/** Read server-sent events. fetch is used because EventSource cannot send a bearer token. */
export async function stream<T>(
  path: string, onEvent: (event: T) => void, options: { method?: string; body?: unknown; signal?: AbortSignal } = {},
) {
  const response = await request(path, options.method ?? "GET", options.body, options.signal);
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop()!;
    for (const event of events) if (event.startsWith("data: ")) onEvent(JSON.parse(event.slice(6)));
  }
}

export async function allRestaurants() {
  const all: Restaurant[] = [];
  for (let skip = 0; ; skip += 100) {
    const page = await api<Restaurant[]>(`/restaurants/?limit=100&skip=${skip}`);
    all.push(...page);
    if (page.length < 100) return all;
  }
}

export const inr = (amount: number | string) => "₹" + Number(amount).toLocaleString("en-IN");
export const words = (status: string) => status.toLowerCase().replaceAll("_", " ");
