# Lab 4: Defined Workflows and Reusable Agent Skills (SKILL.md): Concept Check

Answer in your own words before the Wednesday session (independent work). Your answers feed Section 2 of your lab report (Concept and classical root).

## Q1. A bank wants every loan enquiry classified as personal, business or mortgage and answered by a specialist template. Which pattern is this? Workflow or agent?

_Your answer:_

This is the **routing** pattern: one step classifies the input, and the result decides which specialist path handles it. It's a **workflow**, not an agent, because the steps and branches are fixed in advance by the developer (classify, then one of three templates). The model only fills in the steps; it never decides what to do next or which tools to use. My Lab 4 graph does the same: `classify` feeds `route_by_category`, which sends the complaint to `draft_billing`, `draft_network`, `draft_account` or `draft_other`.

## Q2. Name the five workflow patterns and give a one-line Ghanaian business example of each.

_Your answer:_

1. **Prompt chaining:** a Kumasi bakery's assistant writes a Facebook promotion, checks the prices against the menu, then translates the post into Twi. Each step uses the previous step's output.
2. **Routing:** messages to a power distributor are sorted into billing, outage report or new meter, and each goes to its own handler.
3. **Parallelisation:** an accounts office checks an invoice's VAT calculation, TIN format and supplier details at the same time, then combines the results. (In my graph, `classify` and `extract_details` run in parallel.)
4. **Orchestrator–workers:** a travel agency planning an Accra–Tamale school trip has an orchestrator split the job into transport, accommodation and activities, hand each part to a worker, and combine the answers into one plan.
5. **Evaluator–optimizer:** a telco drafts a customer reply, an evaluator checks it against policy, and the draft is revised until it passes. My `evaluate` → `revise` loop does this, with at most 2 revisions.

## Q3. Why is the `description` field the most important line in a SKILL.md?

_Your answer:_

At the start, the system loads only each skill's `name` and `description`, not the whole file (progressive disclosure). It keeps context small even when many skills are installed. The model then decides from the description alone whether this skill matches the task. If the description is vague, the skill is never loaded when it should be, or it's loaded for the wrong task, and then the instructions, examples and references inside never get used. A good description says **what** the skill does and **when** to use it (and when not). Mine says it drafts replies to *already classified* NetLink complaints and is not for classifying, looking up accounts or making refunds.

## Q4. Should "look up a customer's balance" be a skill or a tool? Why?

_Your answer:_

A **tool**. Looking up a balance means fetching live, exact data from the billing system. That needs code, a database or API connection, authentication and a definite answer. A skill is packaged *know-how* (instructions, examples, references) that tells the model how to do a kind of task well. It can't reach a database, and the model must never make up a balance. The two work together: a balance-lookup tool (for example exposed through MCP, as in Lab 3) returns the number, and a skill such as `complaint-reply` guides how to explain that number to the customer.
