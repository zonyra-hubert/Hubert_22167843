"""Lab 8: agent classes for ChopFast, a fictional Accra food-delivery service.

Each agent type from design.md is a class. Its Prometheus agent descriptor is stored on the class
(DESCRIPTOR), so the design and the code cannot drift apart unnoticed.

    python lab08/agents.py                 # run three orders -> evidence/messages.jsonl
                                           #   and draw order-002 -> evidence/generated_sequence.md
    python lab08/agents.py --descriptors   # print the descriptors as Markdown (compare with design.md)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import deque
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOG = HERE / "evidence" / "messages.jsonl"
MAX_RIDER_TRIES = 3

MENU = {"jollof with chicken": 55, "waakye special": 45, "banku and tilapia": 70, "kelewele": 15}


class Bus:
    """Delivers messages to agents one at a time and writes every message to the log."""

    def __init__(self):
        self.agents: dict[str, "Agent"] = {}
        self.queue: deque[dict] = deque()
        self.log: list[dict] = []

    def register(self, agent: "Agent") -> None:
        self.agents[agent.name] = agent

    def send(self, msg: dict) -> None:
        msg["timestamp"] = datetime.now().isoformat(timespec="seconds")
        self.log.append(msg)
        self.queue.append(msg)

    def run(self) -> None:
        while self.queue:
            msg = self.queue.popleft()
            receiver = self.agents.get(msg["receiver"])
            if receiver:                      # external actors (customer, restaurant, rider_app) have no class
                receiver.handle(msg)


class Agent:
    DESCRIPTOR: dict = {}

    def __init__(self, name: str, bus: Bus):
        self.name, self.bus = name, bus
        bus.register(self)

    def send(self, receiver: str, performative: str, content: dict, conversation_id: str) -> None:
        self.bus.send({"conversation_id": conversation_id, "sender": self.name, "receiver": receiver,
                       "performative": performative, "content": content})

    def handle(self, msg: dict) -> None:
        raise NotImplementedError


# ------------------------------------------------------------------ Order Agent
class OrderAgent(Agent):
    DESCRIPTOR = {
        "Name": "Order Agent",
        "Description": "Takes customer orders, checks items and payment, and owns each order's status until delivery or refund.",
        "Cardinality": "One per order (created when an order arrives)",
        "Lifetime": "From order received until delivered, or cancelled and refunded",
        "Initialisation": "Reads the menu and the customer's payment status; creates the order record",
        "Demise": "Writes the final status to the orders table",
        "Functionalities included": "Order taking, Payment checking, Order tracking",
        "Uses data": "menu, orders, payments",
        "Produces data": "orders (status), refunds",
        "Goals": "Accept valid orders; Get the food prepared; Get the order delivered; Refund failed orders",
        "Percepts": "Order placed (customer), Food ready (restaurant), Rider assigned / no rider (Dispatch Agent)",
        "Actions": "Confirm order, Request preparation, Cancel order at restaurant, Refund via MoMo",
        "Protocols and interactions": "Delivery request with Dispatch Agent; Notify request with Notification Agent",
    }

    def __init__(self, name, bus, paid: bool = True):
        super().__init__(name, bus)
        self.paid, self.status = paid, "new"

    def handle(self, msg):
        cid, perf, c = msg["conversation_id"], msg["performative"], msg["content"]
        if msg["sender"] == "customer" and perf == "request":
            unknown = [i for i in c["items"] if i not in MENU]
            if unknown or not self.paid:
                reason = f"unknown items: {unknown}" if unknown else "payment not received"
                self.status = "rejected"
                self.send("customer", "refuse", {"reason": reason}, cid)
                return
            self.total = sum(MENU[i] for i in c["items"])
            self.order = c
            self.status = "confirmed"
            self.send("customer", "agree", {"order": cid, "total_ghs": self.total}, cid)
            self.send("restaurant", "request", {"prepare": c["items"]}, cid)
            # the restaurant is outside the system; it replies through the restaurant tablet
            self.bus.send({"conversation_id": cid, "sender": "restaurant", "receiver": self.name,
                           "performative": "inform", "content": {"food_ready_in_min": 20}})
        elif msg["sender"] == "restaurant" and perf == "inform":
            self.send("dispatch_agent", "request", {"pickup": "ChopFast partner kitchen, Osu",
                                                    "dropoff": self.order["address"],
                                                    "ready_in_min": c["food_ready_in_min"]}, cid)
        elif msg["sender"] == "dispatch_agent" and perf == "inform":
            self.status = "out for delivery"
            self.send("notification_agent", "request",
                      {"to": self.order["phone"], "text": f"Your order is on its way with {c['rider']}, "
                                                          f"about {c['eta_min']} min."}, cid)
        elif msg["sender"] == "dispatch_agent" and perf == "failure":
            self.status = "refunded"
            self.send("restaurant", "cancel", {"reason": "no rider available"}, cid)
            self.send("notification_agent", "request",
                      {"to": self.order["phone"], "text": f"Sorry, no rider was available. GHS {self.total} "
                                                          "has been refunded to your MoMo wallet."}, cid)


# ------------------------------------------------------------------ Dispatch Agent
class DispatchAgent(Agent):
    DESCRIPTOR = {
        "Name": "Dispatch Agent",
        "Description": "Finds a rider for a ready order, nearest first, trying at most three riders.",
        "Cardinality": "One for the whole system",
        "Lifetime": "Whole system run",
        "Initialisation": "Loads the rider list and their last known positions",
        "Demise": "Releases any rider it had reserved",
        "Functionalities included": "Rider assignment",
        "Uses data": "riders (availability, position)",
        "Produces data": "assignments",
        "Goals": "Assign a rider quickly; Stop after three refusals",
        "Percepts": "Delivery request (Order Agent), Rider accepts / refuses (rider app)",
        "Actions": "Offer job to rider",
        "Protocols and interactions": "Delivery request with Order Agent; Job offer with riders (rider app)",
    }

    def __init__(self, name, bus, riders: list[dict]):
        super().__init__(name, bus)
        self.riders = riders          # nearest first; 'free' says whether that rider will accept
        self.jobs: dict[str, dict] = {}

    def offer(self, cid: str) -> None:
        job = self.jobs[cid]
        rider = self.riders[job["tries"]]
        job["tries"] += 1
        self.send("rider_app", "request", {"rider": rider["name"], "pickup": job["pickup"],
                                           "attempt": job["tries"]}, cid)
        # the rider is outside the system: the rider app answers for them
        self.bus.send({"conversation_id": cid, "sender": "rider_app", "receiver": self.name,
                       "performative": "accept-proposal" if rider["free"] else "refuse",
                       "content": {"rider": rider["name"]} if rider["free"]
                       else {"rider": rider["name"], "reason": "busy"}})

    def handle(self, msg):
        cid, perf, c = msg["conversation_id"], msg["performative"], msg["content"]
        if msg["sender"] == "order_agent" and perf == "request":
            self.jobs[cid] = {"tries": 0, **c}
            self.offer(cid)
        elif msg["sender"] == "rider_app" and perf == "accept-proposal":
            self.send("order_agent", "inform", {"rider": c["rider"], "eta_min": 35}, cid)
        elif msg["sender"] == "rider_app" and perf == "refuse":
            if self.jobs[cid]["tries"] < min(MAX_RIDER_TRIES, len(self.riders)):
                self.offer(cid)
            else:
                self.send("order_agent", "failure",
                          {"reason": f"no rider after {self.jobs[cid]['tries']} attempts"}, cid)


# ------------------------------------------------------------------ Notification Agent
class NotificationAgent(Agent):
    DESCRIPTOR = {
        "Name": "Notification Agent",
        "Description": "Sends SMS updates to customers, one message per request, never more than one per minute per customer.",
        "Cardinality": "One for the whole system",
        "Lifetime": "Whole system run",
        "Initialisation": "Connects to the SMS gateway",
        "Demise": "Flushes unsent messages",
        "Functionalities included": "Customer notification",
        "Uses data": "message templates",
        "Produces data": "SMS log",
        "Goals": "Keep the customer informed",
        "Percepts": "Notify request (Order Agent)",
        "Actions": "Send SMS",
        "Protocols and interactions": "Notify request with Order Agent",
    }

    def handle(self, msg):
        if msg["performative"] == "request":
            self.send("customer", "inform", {"sms": msg["content"]["text"]}, msg["conversation_id"])


AGENT_CLASSES = [OrderAgent, DispatchAgent, NotificationAgent]

# ------------------------------------------------------------------ demo orders
ORDERS = [
    ("order-001", {"items": ["jollof with chicken", "kelewele"], "address": "East Legon", "phone": "0240000001"},
     [{"name": "Rider Kofi", "free": True}, {"name": "Rider Ama", "free": True}, {"name": "Rider Yaw", "free": True}]),
    ("order-002", {"items": ["banku and tilapia"], "address": "Madina", "phone": "0550000002"},
     [{"name": "Rider Kofi", "free": False}, {"name": "Rider Ama", "free": False}, {"name": "Rider Yaw", "free": True}]),
    ("order-003", {"items": ["waakye special"], "address": "Adenta", "phone": "0200000003"},
     [{"name": "Rider Kofi", "free": False}, {"name": "Rider Ama", "free": False}, {"name": "Rider Yaw", "free": False},
      {"name": "Rider Esi", "free": True}]),
]


def run_order(cid: str, order: dict, riders: list[dict]) -> list[dict]:
    bus = Bus()
    OrderAgent("order_agent", bus)
    DispatchAgent("dispatch_agent", bus, riders)
    NotificationAgent("notification_agent", bus)
    bus.send({"conversation_id": cid, "sender": "customer", "receiver": "order_agent",
              "performative": "request", "content": order})
    bus.run()
    return bus.log


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--descriptors", action="store_true", help="print the agent descriptors as Markdown")
    args = ap.parse_args()
    if args.descriptors:
        for cls in AGENT_CLASSES:
            print(f"### {cls.DESCRIPTOR['Name']}\n\n| Field | Value |\n|---|---|")
            for k, v in cls.DESCRIPTOR.items():
                print(f"| {k} | {v} |")
            print()
        return

    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "w") as f:
        for cid, order, riders in ORDERS:
            log = run_order(cid, order, riders)
            for m in log:
                f.write(json.dumps(m) + "\n")
            print(f"{cid}: {len(log)} messages, last: {log[-1]['performative']} -> {log[-1]['receiver']}: "
                  f"{json.dumps(log[-1]['content'])}")
    print(f"wrote {LOG.relative_to(HERE.parent)}")

    # draw the rider-retry order with the provided converter
    out = HERE / "evidence" / "generated_sequence.md"
    diagram = subprocess.run([sys.executable, str(HERE / "log_to_mermaid.py"), str(LOG), "--conversation",
                              "order-002"], capture_output=True, text=True, check=True).stdout
    out.write_text("# Generated sequence diagram (order-002: two riders busy, third accepts)\n\n" + diagram)
    print(f"wrote {out.relative_to(HERE.parent)}")


if __name__ == "__main__":
    main()
