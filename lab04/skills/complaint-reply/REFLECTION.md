# Reflection: complaint-reply skill

- **Helped:** replies follow one fixed shape (subject with ticket, acknowledgement, numbered next steps, contacts), so every draft can be checked automatically by `rule_checks()`.
- **Helped:** loading only the policy section for the routed category kept prompts short and stopped the model inventing prices, deadlines or refund promises that the policy does not allow.
- **Helped:** the good/bad billing examples showed the model what "one apology, no guarantees, use the customer's own figures" means in practice.
- **Did not help:** multi-issue complaints are routed by their first issue, so the second issue's policy section is missing and that part of the reply is vaguer.
- **Did not help:** the word limit (90–180) is sometimes missed on the first draft. The evaluator–optimizer loop is what fixes it, not the skill text.
- **Limitation:** escalation and forbidden-word checks are keyword-based, so wording such as "I will go to the regulator" is not detected as an NCA escalation.
- **Limitation:** the skill can't check a real account, so it can only promise an investigation, never a confirmed refund.
