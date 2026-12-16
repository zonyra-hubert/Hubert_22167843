# Lab 7: Multi-Agent Systems: Orchestration, Roles and Handoffs: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Give two good reasons and one bad reason to split a system into multiple agents.

_Your answer:_

**Good reasons:**
1. **Separate knowledge and responsibility.** The Venue Agent only knows venues and the Catering Agent only knows caterers. Each has a small, focused job that can be tested and changed on its own. Adding a new caterer doesn't touch venue logic.
2. **Too much logic or too many overlapping tools for one agent.** One prompt full of if-then rules for venues, catering, diets and weather becomes unreliable. Splitting it gives each agent fewer, clearer decisions. (Different owners, data access rights or models per agent are also good reasons.)

**Bad reason:** "Multi-agent sounds more advanced." Splitting a task that one agent handles well only adds messages, latency, cost and new failure points (lost context between agents) with no benefit. Start with one agent, and split only when complexity forces it.

## Q2. Which performative should the Venue Agent use when no venue fits the budget? Why not `failure`?

_Your answer:_

**`refuse`.** In FIPA-ACL, `refuse` means "I won't do this action, because its conditions cannot be met", and it gives the reason. Here the request itself is impossible: no venue holds the guests and leaves money for catering. Nothing went wrong while working.

**`failure`** means the agent *agreed* to perform the action and then it broke while being carried out, for example the venue data file could not be read or a booking system crashed. Using `failure` would tell the orchestrator to retry or report a fault, when what the user needs is to change the request (budget, guests or diet). My Venue Agent sends `refuse` with a reason for every rejected venue.

## Q3. What does an A2A agent card contain, and what classical idea does it replace?

_Your answer:_

An A2A agent card is a JSON description published by the agent. It contains:
- name, description and version
- the URL where it receives tasks
- provider
- capabilities (streaming, push notifications)
- default input and output modes
- authentication requirements
- a list of **skills**, each with an id, description, tags and examples.

It replaces FIPA's **Directory Facilitator** (yellow pages) and its service descriptions. Instead of registering with a central directory, each agent describes itself, and other agents discover what it can do by reading its card. My cards are in `agent_cards.json`.

## Q4. What context must the Venue Agent pass to the Catering Agent in the handoff?

_Your answer:_

Everything the Catering Agent needs to decide **without asking anyone again** (see `handoff_context()` in `agents.py`):
- **the event:** number of guests, dietary requirements (e.g. halal) and rain risk
- **the chosen venue:** name and id, whether it has a kitchen open to outside caterers, whether open-flame cooking is allowed, whether it is outdoor, and its other constraints (e.g. must end by 9:00pm)
- **the budget left after the venue:** total budget minus venue cost, including the GHS 1,500 tent for an outdoor venue when rain is possible.

If any of this is missing, the Catering Agent could propose a caterer the venue does not allow (open-flame cooking indoors) or one the client cannot afford.
