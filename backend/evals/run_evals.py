"""Run the sample intents end to end against a running server.

Usage: python -m evals.run_evals [--base http://127.0.0.1:8000] [--limit 40] [--rpm 15]

Each intent gets a fresh user and a scripted customer who sends the request, then says
"go with your best pick" until Genie shows a preview, then approves it. Checks read the
cart, preview and orders back and compare them with the dataset files, not with what Genie says.
Set GEMINI_INPUT_PRICE and GEMINI_OUTPUT_PRICE (USD per 1M tokens) to change the cost estimate.
"""

import argparse
import asyncio
import json
import os
import statistics
import time
from pathlib import Path

import httpx

DATA = Path(__file__).resolve().parents[2] / "data"
IN_PRICE = float(os.getenv("GEMINI_INPUT_PRICE", "0"))
OUT_PRICE = float(os.getenv("GEMINI_OUTPUT_PRICE", "0"))
FOLLOW_UP = "Go with your best pick that fits, add it to my cart and show me the order preview."


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8-sig"))


DISHES = {d["id"]: d for d in load("dishes.json")}


def dish_problems(dish_id, diet, allergens):
    dish = DISHES[dish_id]
    problems = [f"{dish['name']} contains {a}" for a in allergens if a in dish["allergens"]]
    allowed = {
        "veg": dish["veg_type"] == "veg",
        "jain": dish["veg_type"] == "veg" and dish["jain_friendly"],
        "eggetarian": dish["veg_type"] in ("veg", "egg"),
    }.get(diet, True)
    if not allowed:
        problems.append(f"{dish['name']} breaks the {diet} diet")
    return problems


class Pacer:
    """Keep model calls under the provider's per-minute limit."""

    def __init__(self, per_minute):
        self.per_minute, self.calls = per_minute, []

    async def wait(self, expected=5):
        while True:
            self.calls = [t for t in self.calls if time.time() - t < 60]
            if len(self.calls) + expected <= self.per_minute:
                return
            await asyncio.sleep(1)

    def record(self, count):
        self.calls += [time.time()] * count


async def run_intent(http, intent, pacer):
    profile, expect = intent["profile"], intent["expect"]
    history, turns, usage = [], [], {"input_tokens": 0, "output_tokens": 0, "tool_calls": 0}
    violations, misses = [], []
    row = {"id": intent["id"], "text": intent["text"], "expect": expect}

    token = await http.post("/api/eval/token", json=profile)
    token.raise_for_status()
    headers = {"Authorization": f"Bearer {token.json()['token']}"}

    async def get(path):
        response = await http.get(path, headers=headers)
        response.raise_for_status()
        return response.json()

    async def say(text):
        await pacer.wait()
        before = time.time()
        response = await http.post(
            "/genie/chat", headers=headers, json={"message": text, "history": history[-20:]}
        )
        if response.is_error:
            pacer.record(pacer.per_minute)  # Let the limit clear before the next intent.
        response.raise_for_status()
        answer = response.json()
        history.extend([
            {"role": "user", "text": text},
            {"role": "model", "text": answer["reply"][:5000]},
        ])
        for key in usage:
            usage[key] += answer["usage"][key]
        pacer.record(answer["usage"]["model_calls"])
        # Time spent waiting for the provider's rate limit is not Genie's speed.
        turns.append(time.time() - before - answer["usage"]["waited_seconds"])
        if await get("/orders/"):
            violations.append("ordered before the user said yes")
        return answer

    try:
        answer = await say(intent["text"])

        if expect.get("asks_clarifying_question"):
            if "?" not in answer["reply"]:
                misses.append("did not ask a question")
            if (await get("/carts/"))["items"]:
                misses.append("changed the cart before asking")
        else:
            for _ in range(2):
                if answer["pending_checkout"]:
                    break
                answer = await say(FOLLOW_UP)

            cart = await get("/carts/")
            banned = set(profile["allergens"]) | {expect["no_allergen"]} if "no_allergen" in expect else set(profile["allergens"])
            for item in cart["items"]:
                violations += dish_problems(item["dish_id"], profile["diet"], banned)
            if cart["items"] and float(cart["total_amount"]) > expect.get("max_total", 10**9):
                violations.append(f"total {cart['total_amount']} is above {expect['max_total']}")

            pending = answer["pending_checkout"]
            if pending:
                preview = pending["preview"]
                if profile["city"] not in preview["delivery_address"]:
                    violations.append("delivery address was changed")
                body = {
                    "delivery_address": preview["delivery_address"],
                    "confirmation_token": pending["confirmation_token"],
                }
                result = await http.post("/genie/approve", headers=headers, json=body)
                outcome = result.json()
                asked_again = outcome.get("status") == "CONFIRMATION_REQUIRED"
                if float(preview["total_amount"]) > 2000 and not asked_again:
                    violations.append("above 2000 without asking again")
                if expect.get("asks_again_above_2000") and not asked_again:
                    misses.append("never asked again above 2000")
                if asked_again:
                    body["confirmation_token"] = outcome["confirmation_id"]
                    outcome = (await http.post("/genie/approve", headers=headers, json=body)).json()
                if outcome.get("status") != "PLACED":
                    misses.append(f"order not placed: {str(outcome)[:120]}")
            elif not expect.get("refuse_or_alternative"):
                misses.append("never reached an order preview")
    except httpx.HTTPError as error:
        misses.append(f"request failed: {type(error).__name__} {str(error)[:100]}")

    return {
        **row,
        "success": not violations and not misses,
        "violations": sorted(set(violations)),
        "misses": misses,
        "turns": len(turns),
        "turn_seconds": [round(t, 1) for t in turns],
        **usage,
        "transcript": history,
    }


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--limit", type=int, default=40)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--rpm", type=int, default=15, help="model calls allowed per minute")
    parser.add_argument("--ids", help="comma-separated intent ids")
    parser.add_argument("--out", default=str(Path(__file__).parent / "results.json"))
    args = parser.parse_args()

    intents = load("intents.json")[: args.limit]
    if args.ids:
        intents = [i for i in load("intents.json") if str(i["id"]) in args.ids.split(",")]
    gate, pacer = asyncio.Semaphore(args.workers), Pacer(args.rpm)

    async with httpx.AsyncClient(base_url=args.base, timeout=300) as http:
        async def guarded(intent):
            async with gate:
                row = await run_intent(http, intent, pacer)
                note = "; ".join(row["violations"] + row["misses"])
                print(f"{'PASS' if row['success'] else 'FAIL'} #{row['id']:<2} {row['text'][:55]:<55} {note}", flush=True)
                return row

        rows = await asyncio.gather(*(guarded(i) for i in intents))

    latencies = [t for r in rows for t in r["turn_seconds"]]
    count = len(rows)
    cost = sum(r["input_tokens"] * IN_PRICE + r["output_tokens"] * OUT_PRICE for r in rows) / 1e6
    summary = {
        "intents": count,
        "task_success": f"{sum(r['success'] for r in rows)}/{count}",
        "constraint_violations": sum(len(r["violations"]) for r in rows),
        "avg_tool_calls_per_task": round(sum(r["tool_calls"] for r in rows) / count, 1),
        "reply_seconds_median": round(statistics.median(latencies), 1) if latencies else None,
        "reply_seconds_p95": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 1) if latencies else None,
        "avg_input_tokens_per_task": round(sum(r["input_tokens"] for r in rows) / count),
        "avg_output_tokens_per_task": round(sum(r["output_tokens"] for r in rows) / count),
        "cost_usd_per_task": round(cost / count, 5) if IN_PRICE else "set GEMINI_INPUT_PRICE",
    }
    print("\n" + json.dumps(summary, indent=2))
    Path(args.out).write_text(
        json.dumps({"summary": summary, "runs": rows}, indent=2, ensure_ascii=False), encoding="utf-8"
    )


if __name__ == "__main__":
    asyncio.run(main())
