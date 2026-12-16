# Lab 8: Architectural Design: ChopFast Food Delivery (fictional)

ChopFast takes food orders from customers in Accra, has a partner kitchen prepare them, and finds a rider
to deliver them. This document turns the system's functionalities into **agent types**, describes each one
with a Prometheus **agent descriptor**, and specifies their interactions with **AUML** diagrams.
The agents are implemented in [`agents.py`](agents.py).

## 1. Functionalities and data

| Functionality | What it does | Reads | Writes |
|---|---|---|---|
| Order taking | Check items against the menu, create the order | menu | orders |
| Payment checking | Confirm the MoMo payment before cooking starts | payments | orders |
| Order tracking | Keep the order's status from confirmed to delivered or refunded | orders | orders, refunds |
| Rider assignment | Offer the job to riders, nearest first | riders | assignments |
| Customer notification | Send SMS updates | message templates | SMS log |

## 2. Grouping functionalities into agent types

| Agent type | Functionalities | Why grouped this way |
|---|---|---|
| **Order Agent** | Order taking, Payment checking, Order tracking | All three read and write the **orders** table and run one after another for the same order. Keeping them in one agent avoids sharing a table between agents (data coupling) and gives a cohesive agent you can name without "and". |
| **Dispatch Agent** | Rider assignment | Different data (riders), different timing (only after the food is ready) and a separate loop with its own failure rule. One instance serves all orders. |
| **Notification Agent** | Customer notification | Reused by every other functionality. Isolating it means the SMS gateway can change without touching order logic. |

The **restaurant**, the **rider app** and the **customer** are outside the system. Messages to them are actions,
and messages from them are percepts.

### Agent acquaintance diagram

```mermaid
graph LR
  OA[Order Agent<br/>1 per order] --- DA[Dispatch Agent<br/>1]
  OA --- NA[Notification Agent<br/>1]
```

**Coupling:** 2 links out of a possible 3 × 2 / 2 = 3, a link density of **0.67**. The Dispatch and Notification
agents never talk to each other. The Order Agent is the centre of a small star. With one Order Agent per order there is
no single run-time bottleneck there. The Dispatch Agent is a shared singleton, which could become a bottleneck at peak hours
(a possible later change is one Dispatch Agent per area).

## 3. Agent descriptors

The same descriptors are stored in code as `DESCRIPTOR` on each class. `python lab08/agents.py --descriptors` prints them for comparison.

### Order Agent

| Field | Value |
|---|---|
| Name | Order Agent |
| Description | Takes customer orders, checks items and payment, and owns each order's status until delivery or refund. |
| Cardinality | One per order (created when an order arrives) |
| Lifetime | From order received until delivered, or cancelled and refunded |
| Initialisation | Reads the menu and the customer's payment status; creates the order record |
| Demise | Writes the final status to the orders table |
| Functionalities included | Order taking, Payment checking, Order tracking |
| Uses data / Produces data | menu, orders, payments / orders (status), refunds |
| Goals | Accept valid orders; Get the food prepared; Get the order delivered; Refund failed orders |
| Percepts | Order placed (customer), Food ready (restaurant), Rider assigned / no rider (Dispatch Agent) |
| Actions | Confirm order, Request preparation, Cancel order at restaurant, Refund via MoMo |
| Protocols and interactions | Delivery request with Dispatch Agent; Notify request with Notification Agent |

### Dispatch Agent

| Field | Value |
|---|---|
| Name | Dispatch Agent |
| Description | Finds a rider for a ready order, nearest first, trying at most three riders. |
| Cardinality | One for the whole system |
| Lifetime | Whole system run |
| Initialisation | Loads the rider list and their last known positions |
| Demise | Releases any rider it had reserved |
| Functionalities included | Rider assignment |
| Uses data / Produces data | riders (availability, position) / assignments |
| Goals | Assign a rider quickly; Stop after three refusals |
| Percepts | Delivery request (Order Agent), Rider accepts / refuses (rider app) |
| Actions | Offer job to rider |
| Protocols and interactions | Delivery request with Order Agent; Job offer with riders (rider app) |

### Notification Agent

| Field | Value |
|---|---|
| Name | Notification Agent |
| Description | Sends SMS updates to customers, one message per request, never more than one per minute per customer. |
| Cardinality | One for the whole system |
| Lifetime | Whole system run |
| Initialisation | Connects to the SMS gateway |
| Demise | Flushes unsent messages |
| Functionalities included | Customer notification |
| Uses data / Produces data | message templates / SMS log |
| Goals | Keep the customer informed |
| Percepts | Notify request (Order Agent) |
| Actions | Send SMS |
| Protocols and interactions | Notify request with Order Agent |

## 4. System overview diagram

The static structure: all agents, the percepts that reach them, the actions they take, the data they own and the messages between them.

```mermaid
flowchart LR
  P1>Order placed]:::percept --> OA
  P2>Food ready]:::percept --> OA
  P3>Rider accepts / refuses]:::percept --> DA
  OA[Order Agent] -- delivery request --> DA[Dispatch Agent]
  DA -- rider assigned / failure --> OA
  OA -- notify request --> NA[Notification Agent]
  OA --> A1[/Request preparation, cancel, refund/]:::action
  DA --> A2[/Offer job to rider/]:::action
  NA --> A3[/Send SMS/]:::action
  OA <--> D1[(orders, payments, menu)]
  DA <--> D2[(riders, assignments)]
  NA --> D3[(SMS log)]
  classDef percept fill:#eef,stroke:#669
  classDef action fill:#efe,stroke:#696
```

## 5. AUML interaction diagrams

### 5.1 Place and deliver an order (with the rider retry loop)

`loop` repeats the rider offer at most three times. `alt` shows the two outcomes.

```mermaid
sequenceDiagram
  actor C as Customer
  participant OA as Order Agent
  participant R as Restaurant
  participant DA as Dispatch Agent
  participant RA as Rider app
  participant NA as Notification Agent
  C->>OA: request(order: items, address, phone)
  OA-->>C: agree(order id, total GHS)
  OA->>R: request(prepare items)
  R-->>OA: inform(food ready in 20 min)
  OA->>DA: request(pickup, dropoff, ready time)
  loop up to 3 riders, nearest first, until one accepts
    DA->>RA: request(job offer to next rider)
    RA-->>DA: refuse(busy) or accept-proposal
  end
  alt a rider accepted
    DA-->>OA: inform(rider, ETA)
    OA->>NA: request(notify: on its way)
    NA-->>C: inform(SMS: rider and ETA)
  else three riders refused
    DA-->>OA: failure(no rider after 3 attempts)
    OA->>R: cancel(order)
    OA->>NA: request(notify: refunded)
    NA-->>C: inform(SMS: refund)
  end
```

### 5.2 Order rejected at the start

`alt` covers the two checks the Order Agent makes before anything is cooked. Nothing reaches the restaurant or the Dispatch Agent.

```mermaid
sequenceDiagram
  actor C as Customer
  participant OA as Order Agent
  participant R as Restaurant
  C->>OA: request(order)
  alt an item is not on the menu
    OA-->>C: refuse(unknown items)
  else MoMo payment not received
    OA-->>C: refuse(payment not received)
  else items valid and paid
    OA-->>C: agree(order id, total)
    OA->>R: request(prepare items)
  end
```

## 6. Design compared with the running system

`python lab08/agents.py` runs three orders and logs every message to `evidence/messages.jsonl`. It then draws
order-002 with `log_to_mermaid.py` into `evidence/generated_sequence.md`.

| Order | Riders | Expected (diagram 5.1) | Logged |
|---|---|---|---|
| order-001 | first rider free | loop runs once, "accepted" branch | see evidence |
| order-002 | two busy, third free | loop runs three times, "accepted" branch | see evidence |
| order-003 | three busy, fourth free | loop stops at 3, "refused" branch: cancel and refund | see evidence |

The generated diagram shows one path *as it happened* (an instance). The AUML diagram shows *all* allowed paths, using loop and alt.
Checking that each logged run is one path through the designed diagram is how the design is verified.
