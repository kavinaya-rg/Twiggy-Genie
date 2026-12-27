# Twiggy Genie

Order food from any AI assistant over MCP, or from Twiggy's own chat, Genie.

- **Commerce API** (FastAPI, Postgres): restaurants, dish search with delivery time, carts, orders and an order-status simulator.
- **MCP server** at `/mcp` (Streamable HTTP, one bearer token per user).
- **Genie web app** (Next.js): streaming chat, visible tool calls, live cart and live order tracking.

How it fits together, and why: [ARCHITECTURE.md](ARCHITECTURE.md).

## Run it

You need Python 3.11+, Node 20+, a Postgres database and a Gemini API key.

```bash
# Backend, on http://127.0.0.1:8000
cd backend
python -m venv .venv
.venv/Scripts/activate            # macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then fill in the three required values
python create_tables.py
python seed_data.py               # 120 restaurants, 3,000 dishes
uvicorn app.main:app --port 8000

# Frontend, on http://localhost:3000, in a second terminal
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

API docs are at http://127.0.0.1:8000/docs.

## Connect an MCP client

Get a test token. This creates a fresh user with the given profile, and the token lasts 24 hours:

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

Use it as the bearer token. For Cursor and other clients that accept headers:

```json
{
  "mcpServers": {
    "twiggy": {
      "url": "http://127.0.0.1:8000/mcp",
      "headers": { "Authorization": "Bearer YOUR_TOKEN" }
    }
  }
}
```

For MCP Inspector, run `npx @modelcontextprotocol/inspector`, choose Streamable HTTP, and add the same URL and token.

| Tool | What it does |
|---|---|
| `search_restaurants`, `search_dishes`, `get_menu` | Find food. Dish search leaves out anything that breaks the user's diet or allergens |
| `add_to_cart`, `update_cart_item`, `clear_cart`, `view_cart` | Manage the cart |
| `preview_order` | Full preview and a `confirmation_id` valid for 5 minutes |
| `place_order` | Needs that `confirmation_id`. Above ₹2,000 or the user's budget it returns `CONFIRMATION_REQUIRED` and a new id, so the user is asked again |
| `track_order`, `cancel_order`, `list_past_orders` | After ordering |
| `get_profile` | Diet, allergens, city, address and budget |

## Tests

From `backend`:

```bash
python -m pytest tests                              # unit and API tests, in-memory database
python -m evals.mcp_check http://127.0.0.1:8000     # a real MCP client against a running server
python -m evals.run_evals --base http://127.0.0.1:8000
```

The last two create throwaway users, so point the server at a test database.

## Evals

`evals/run_evals.py` runs the 40 sample intents end to end with a scripted customer. It checks carts, previews and orders against the dataset files, not against what Genie says.

Run on 27 December 2026, all 40 intents, `gemini-3.5-flash-lite` on the free plan:

| Measure | Result |
|---|---|
| Task success | 35/40 |
| Constraint violations (diet, allergen, price, ordering without a yes) | 0 |
| Tool calls per task | 6.5 |
| Reply time | 8.6 s median, 14.7 s at the 95th percentile |
| Cost per task | about $0.007, at $0.30 in and $2.50 out per 1M tokens |

Token, tool-call and cost averages include the unfinished tasks below, so they are slightly low. Prices are from third-party listings. Reply time leaves out waiting for the rate limit.

The five failures:

- **#38, #39, #40:** the Gemini free plan's 500 requests a day ran out, so Genie never finished. These need a rerun.
- **#20, dessert under ₹150 in Mumbai:** the dataset has no nut-free vegetarian dessert there. Genie said so, which is right, but the script expects an order and counts it as a failure.
- **#34, the same request in Hyderabad:** no such dessert there either, but Genie kept searching until it hit its limit and gave no useful answer. Since then, its last step has to be an answer. A unit test covers this, but it has not been rerun with the live model.

Full transcripts are in `backend/evals/results.json`.
