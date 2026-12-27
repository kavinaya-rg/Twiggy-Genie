"""Order-status simulator.

An order moves one step every ORDER_STEP_SECONDS. The step is worked out from the order's
age whenever it is read, so it survives restarts and needs no background worker.
"""

import os
from datetime import datetime, timezone

ORDER_STATUSES = ["placed", "accepted", "preparing", "out_for_delivery", "delivered"]
STEP_SECONDS = max(1, int(os.getenv("ORDER_STEP_SECONDS", "60")))


def sync_status(order, now: datetime | None = None) -> bool:
    """Move the order forward if enough time has passed. Returns True if it changed."""
    if order.status not in ORDER_STATUSES:
        return False
    created = order.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    age = ((now or datetime.now(timezone.utc)) - created).total_seconds()
    target = min(int(max(age, 0) // STEP_SECONDS), len(ORDER_STATUSES) - 1)
    if target <= ORDER_STATUSES.index(order.status):
        return False
    order.status = ORDER_STATUSES[target]
    return True
