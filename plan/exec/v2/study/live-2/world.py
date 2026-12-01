"""Seeded lookup tables and the five native Ollama tool definitions."""

import json
import random
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta

Row = dict[str, str]
PARAMETERS = {
    "find_customer": ("name", "Find a customer by full name."),
    "list_orders": ("customer_id", "List the customer's order IDs and placement dates."),
    "get_order": ("order_id", "Look up an order's warehouse and item."),
    "get_warehouse": ("warehouse_id", "Look up a warehouse's courier and city."),
    "get_courier": ("courier_id", "Look up a courier's name and phone number."),
}
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {param: {"type": "string"}},
                "required": [param],
                "additionalProperties": False,
            },
        },
    }
    for name, (param, description) in PARAMETERS.items()
]


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


@dataclass
class World:
    customers: dict[str, Row]
    listings: dict[str, list[Row]]
    orders: dict[str, Row]
    warehouses: dict[str, Row]
    couriers: dict[str, Row]

    def call(self, tool: str, args: Mapping[str, object]) -> Row | list[Row]:
        if tool not in PARAMETERS:
            return {"error": "unknown tool"}
        param = PARAMETERS[tool][0]
        key = args.get(param)
        if set(args) != {param} or not isinstance(key, str):
            return {"error": "invalid arguments"}
        tables: dict[str, dict[str, Row] | dict[str, list[Row]]] = {
            "find_customer": self.customers,
            "list_orders": self.listings,
            "get_order": self.orders,
            "get_warehouse": self.warehouses,
            "get_courier": self.couriers,
        }
        return tables[tool].get(key, {"error": "not found"})


def build_world(seed: int) -> World:
    rng = random.Random(seed)
    world = World({}, {}, {}, {}, {})
    names = [
        f"{first} {last}"
        for first in ("Sam", "Rosa", "Priya", "Jon", "Imani", "Mei", "Leo", "Asha")
        for last in ("Shaw", "Cole", "Price", "Lane", "Ali", "Ray", "Reed", "Bell")
    ]
    cities = ["Bath", "Leeds", "York", "Hull"]
    courier_ids = [f"K-{n}" for n in rng.sample(range(100, 1000), 4)]
    warehouse_ids = [f"W-{n}" for n in rng.sample(range(10, 100), 4)]
    phones = rng.sample(range(1000), 4)
    for k, w, city, phone, name in zip(
        courier_ids, warehouse_ids, cities, phones, rng.sample(names, 4), strict=True
    ):
        world.warehouses[w] = {"warehouse_id": w, "courier_id": k, "city": city}
        world.couriers[k] = {"courier_id": k, "name": name, "phone": f"+44 7700 900{phone:03d}"}

    order_ids = iter(rng.sample(range(10000, 100000), 16))
    for name, number in zip(rng.sample(names, 4), rng.sample(range(1000, 10000), 4), strict=True):
        customer = f"C-{number}"
        world.customers[name] = {"customer_id": customer}
        listing: list[Row] = []
        for day in rng.sample(range(730), rng.randint(2, 4)):
            order = f"O-{next(order_ids)}"
            placed = date(2024, 1, 1) + timedelta(days=day)
            listing.append({"order_id": order, "placed": placed.isoformat()})
            world.orders[order] = {
                "order_id": order,
                "warehouse_id": rng.choice(warehouse_ids),
                "item": rng.choice(["lamp", "mug", "book", "scarf", "clock"]),
            }
        world.listings[customer] = listing
    return world
