"""Generate the fixed task manifest, or load it in its registered order."""

import json
from pathlib import Path
from typing import TypedDict

from world import build_world

MANIFEST = Path(__file__).with_name("tasks.json")


class Key(TypedDict):
    order_id: str
    phone: str


class Task(TypedDict):
    seed: int
    customer_name: str
    key: Key


def make_task(seed: int) -> Task:
    world = build_world(seed)
    name = next(iter(world.customers))
    orders = world.listings[world.customers[name]["customer_id"]]
    latest = max(orders, key=lambda order: order["placed"])["order_id"]
    warehouse = world.warehouses[world.orders[latest]["warehouse_id"]]
    return {
        "seed": seed,
        "customer_name": name,
        "key": {"order_id": latest, "phone": world.couriers[warehouse["courier_id"]]["phone"]},
    }


def task_text(name: str) -> str:
    return (
        f"Customer {name} wants the order id of their most recent order and the phone "
        "number of the courier who will deliver it. Use the tools. Reply with one line: "
        "ORDER_ID PHONE."
    )


def manifest_bytes() -> bytes:
    groups = {"study": range(1001, 1017), "warmup": range(2001, 2009)}
    manifest = {group: [make_task(seed) for seed in seeds] for group, seeds in groups.items()}
    return (json.dumps(manifest, indent=2) + "\n").encode()


if __name__ == "__main__":
    import sys

    sys.stdout.buffer.write(manifest_bytes())
