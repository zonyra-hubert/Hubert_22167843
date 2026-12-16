# Lab 8: Architectural Design and AUML Interaction Diagrams: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Two functionalities both read and write the orders table and run one after the other. Should they be in the same agent? Why?

_Your answer:_

**Yes, usually.** Prometheus groups functionalities by **cohesion** and to reduce **coupling**:
- **Shared data:** if two agents both write the orders table, they must coordinate every update or risk overwriting each other. In one agent, the table has a single owner.
- **One after the other:** if they always run in sequence for the same order, splitting them adds a message on every order with no gain in parallelism.

In my design, Order taking, Payment checking and Order tracking are all in the **Order Agent** for this reason. You would split them only if they needed different cardinality (one per order versus one for the whole system), had very different owners, or the agent became too large to name without "and".

## Q2. List the eight fields of a Prometheus agent descriptor.

_Your answer:_

From Padgham and Winikoff (Section 5.4), the descriptor records:
1. **Name**
2. **Description**: what the agent does in the system
3. **Cardinality**: how many instances (one, a fixed number, or one per customer/order)
4. **Lifetime**: when instances are created and destroyed
5. **Initialisation**: what it must do at start (e.g. read the menu)
6. **Demise**: what it must clean up at the end
7. **Functionalities included**
8. **Data used and produced**

These are extended with fields taken from the functionality descriptors: **goals**, **percepts** responded to, **actions**, and **protocols/interactions** with other agents. My descriptors in `design.md` (and `DESCRIPTOR` in `agents.py`) contain all of them.

## Q3. Which AUML fragment would you use for "if the rider is not free, try the next rider up to three times"?

_Your answer:_

A **`loop`** fragment with a guard, such as *loop (up to 3 riders, until one accepts)*, around the job offer (`request`) and the rider's reply (`refuse` or `accept-proposal`). Followed by an **`alt`** fragment for the two outcomes: rider found (`inform` to the Order Agent) or three refusals (`failure` → cancel and refund). See diagram 5.1 in `design.md`. In code it is `MAX_RIDER_TRIES = 3` in the Dispatch Agent.

## Q4. What is the difference between a system overview diagram and an interaction diagram?

_Your answer:_

- **System overview diagram:** shows the **static structure** of the whole system in one picture: every agent type, the percepts arriving, the actions taken, the shared data stores, and which agents exchange messages. It shows *who is connected to what*, but no order or timing.
- **Interaction diagram (AUML sequence):** shows the **dynamic behaviour** of one scenario or protocol: which messages are sent between which agents, **in what order over time**, with fragments (loop, alt, opt) for repetition and choices.

The overview is like a map; the interaction diagram is like a route on that map for one journey.
