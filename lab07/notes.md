# Lab 7 notes: FIPA-ACL compared with A2A

1. **Message vs task:** FIPA-ACL exchanges single messages whose *performative* (request, propose, refuse, inform…) states the speaker's intention. A2A exchanges *tasks* with a lifecycle (submitted, working, input-required, completed, failed) and the messages and artifacts inside them.
2. **Finding agents:** FIPA uses a Directory Facilitator, a yellow-pages service agents register with. A2A uses an **agent card** (JSON at a well-known URL) describing the agent's skills, endpoint, input/output modes and authentication.
3. **Content:** FIPA content is written in a formal content language and ontology that both agents must share. A2A content is ordinary text, JSON or files, because LLM agents can interpret natural language.
4. **Transport:** FIPA defined its own transports (IIOP, HTTP via a platform such as JADE). A2A runs over standard web technology: HTTP, JSON-RPC and server-sent events for streaming.
5. **In my build:** messages keep FIPA's explicit performatives, sender/receiver, `conversation_id` and `in_reply_to`, which makes the log easy to read and to draw (Lab 8). The agents also describe themselves with A2A-style cards (`agent_cards.json`).
