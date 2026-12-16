# Lab 6: Prometheus System Specification for AI Agents: Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. Name the three Prometheus phases and one artefact from each.

_Your answer:_

1. **System specification:** what the system must do and how it meets its environment. Artefacts: the **goal hierarchy**, **scenarios**, functionality descriptors, and the percepts/actions/data interface. (My `spec.md`.)
2. **Architectural design:** which agent types exist and how they interact. Artefacts: **agent descriptors**, the agent acquaintance diagram, **interaction diagrams/protocols** and the system overview diagram. (Lab 8.)
3. **Detailed design:** the inside of each agent. Artefacts: **capability and plan descriptors**, event descriptors and the agent overview diagram. (Lab 9: plans, alternatives, plan failure.)

## Q2. Rewrite "Booking screen" as a goal.

_Your answer:_

"**Book an appointment for the patient**" (in my spec: G1 *Book appointments*, with sub-goals G1.1–G1.4). A screen is one possible *way* of achieving something, a design decision taken too early. A goal states the outcome the system must achieve, so it stays true whether the patient books through WhatsApp, a web page or a receptionist.

## Q3. Which question do you ask to move down a goal hierarchy, and which to move up?

_Your answer:_

- **Down: "How?"** How do we book appointments? Identify the patient (G1.1), find a slot (G1.2), confirm (G1.3), offer an alternative if none is free (G1.4).
- **Up: "Why?"** Why do we find a slot? To book an appointment (G1). Why book appointments? So patients get the right care at the right time (G0).

## Q4. Why must "patient mentions chest pain" appear as a scenario, not just a rule in the prompt?

_Your answer:_

A prompt rule is only a request to the model. The model can miss it when the message is mainly about booking ("I want to see a doctor tomorrow, I have chest pain"), and nobody can test or trace it. As a **scenario** (my S2), the emergency path becomes part of the *design*:
- it has its own goals (G3.1–G3.3)
- it has a percept tool (`check_red_flags`, plain code that can't be talked out of it)
- it has required actions (emergency advice and `alert_nurse`)
- it has an expected outcome: no booking.

It can then be checked automatically. `scenario_check.py` fails the design if `check_red_flags` doesn't run before a booking, or if an emergency still gets booked or doesn't alert the nurse. It also becomes a test case for Lab 10 evaluation.
