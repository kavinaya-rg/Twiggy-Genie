# Architecture

```
Claude, Cursor, any MCP client ──┐
                                 ├─ bearer token ─► /mcp ─► tools ─┐
Web app ─► /genie/chat/stream ─► Gemini loop ──────┘              ├─► commerce code ─► Postgres
Web app ─► REST API (carts, orders, dishes, profile) ─────────────┘
```

One FastAPI process serves the REST API, the MCP server and Genie. Genie is an MCP client of the same `/mcp` endpoint that outside assistants use, so there is one set of tools and one set of rules.

| Code | Job |
|---|---|
| `backend/app/core/guardrails.py` | Diet, allergen, closed-restaurant, spending and hidden-instruction rules |
| `backend/app/core/search.py`, `geo.py` | Dish search and delivery time |
| `backend/app/core/simulator.py` | Order status over time |
| `backend/app/mcp/` | MCP tools, output schemas and per-request authentication |
| `backend/app/agent/` | Genie's instructions and tool loop |
| `backend/evals/` | Sample-intent evals and the MCP contract check |
| `frontend/` | Web app |

## Decisions

**The confirmation id lives in code.** A model can be talked into anything, including by text in a restaurant description. `preview_order` returns a signed token holding the user, the cart, a hash of its items, prices and address, and a 5-minute expiry. `place_order` recomputes the hash, so a made-up, expired, reused or stolen id fails, and so does one from before the cart changed.

**Genie cannot place orders at all.** `place_order` is removed from its tools and the confirmation id is removed from what it sees. Only the user's click, or a typed "yes" while a preview is open, calls `/genie/approve`.

**A second yes for expensive orders.** Above ₹2,000 or the user's budget, the first id returns `CONFIRMATION_REQUIRED` with a new id instead of an order. Nothing is ordered until that second id comes back.

**Diet and allergens are checked three times.** Search hides unsuitable dishes, the cart refuses them, and checkout checks again in case the profile changed. Words are normalised first, so "milk" matches `dairy` and "nuts" covers both peanuts and tree nuts.

**Hidden instructions.** Sentences in restaurant descriptions that address an assistant are dropped before any assistant sees them. This filter is only a first layer: the rules above hold even if something gets through.

**Ask or act.** Genie asks one question when the request has no dish, cuisine or constraint to search on ("something nice"), or refers to something that does not exist ("make it two" with an empty chat). Otherwise it searches and proposes. This is in its instructions, and the evals measure it.

**Per-user isolation.** Every cart and order query filters on the user in the token. MCP runs stateless, so each request is tied to its own token and no session can be shared between users.

**Delivery time** is prep time plus travel: straight-line distance × 1.3 at 25 km/h, from the restaurant to the user's coordinates, or to their city centre if none are saved.

**Order status** is worked out from the order's age when it is read, one step per minute by default. It needs no background worker and survives restarts. The web app receives changes over server-sent events.

## Known limits

- Delivery time uses the city centre unless coordinates are saved; street addresses are not geocoded.
- Food photos are stock images chosen by dish name.
- An outside MCP client decides for itself when the user has said yes. The server guarantees that a preview happened, not that a person read it.
- `/api/eval/token` is open to anyone, as the contract requires. It only creates new, empty users.
