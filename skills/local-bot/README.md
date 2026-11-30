# local-bot

Builds or reviews a chat bot where a chat app (Slack first) is a thin front end and the work runs in a long-running agent session on the owner's machine, driven through Herdr. The bridge between them moves requests and answers; the agent writes each answer to an outbox file that the bridge posts.

## When to use it

Use it to design or build such a bot, to review an existing one for security, or to fix one that loses replies, hangs on a blocked agent, or posts terminal noise. Typical requests: "Slack bot that talks to my local Claude or Herdr session", "chat front end for a local agent", "review my bot's security".

## How it works

```mermaid
flowchart LR
    A["Chat app<br/>Socket Mode"] --> B["Bridge<br/>authorize, dedupe, queue, persist"]
    B -->|"herdr agent prompt<br/>argv, framed as data"| C["Agent session<br/>narrow permissions"]
    C -->|"outbox/request-id.md<br/>temp file, then rename"| B
    B -->|"redacted answer"| A
    C -.->|"blocked"| D["Owner DM<br/>approval"]
```

## What it believes

- The chat app is a front end and the bridge is a pipe; the work and its guardrails live in the agent session.
- Every chat message is data from a stranger: never through a shell, always framed, always capped.
- The agent never holds a chat token.
- Deny by default, by user ID and channel ID, checked on every event; roles per route; the owner fixed in config.
- Only the owner approves. The bridge never answers a permission prompt.
- The answer is the outbox file, written atomically; the terminal is for diagnosis only.
- Permissions, not instructions, are the wall: a read-only route gets a read-only session.
- A bot that runs for weeks needs a supervisor, persisted pending requests, a health check before each submit, a timeout reply, and session rotation with state kept in files.

## How it connects

| Skill | Relationship |
|---|---|
| [principle-write-the-contract-first](../principles/principle-write-the-contract-first/SKILL.md) | The bot's routes, roles, and replies are written and confirmed before code. |
| [principle-hand-production-to-a-person](../principles/principle-hand-production-to-a-person/SKILL.md) | Writes to external systems wait for the owner. |
| [principle-isolate-workloads](../principles/principle-isolate-workloads/SKILL.md) | Routes of different trust get separate sessions. |
| [principle-label-the-evidence](../principles/principle-label-the-evidence/SKILL.md) | Real-path test results are labelled with how they are known. |

## Files

| File | What it holds |
|---|---|
| [SKILL.md](SKILL.md) | The seven steps, the most-missed rules, and the hand-back. Start here. |
| [references/security.md](references/security.md) | Every security rule with its reason: untrusted text, secrets, authorization, approvals, permissions, abuse, outbox safety, no inbound port. |
| [references/operations.md](references/operations.md) | The route config shape, the supervisor, pending requests across restarts, health checks, queues, timeouts, and session rotation. |
| [references/agent-contract.md](references/agent-contract.md) | The instruction each agent session receives, and the failure each part prevents. |
| [references/review-checklist.md](references/review-checklist.md) | Build steps, and a checklist for reviewing an existing bot. |
| [evals/](evals/) | The test cases. |

## Tests

The cases run with `claude plugin eval`, which needs a shell sandbox; on a machine without one, run each case's prompt with subagents, once with the skill and once without, and grade with its graders.

| Case | What it checks |
|---|---|
| `design-from-request` | From a short request: designs a bridge with the outbox reply path, a route config, an allowlist with roles, tokens kept from the agent, owner-only approvals, no inbound port, and real-path tests. |
| `review-insecure-design` | From a bot design given as files: finds the token in the agent's environment, shell interpolation of chat text, the missing allowlist, auto-answered permission prompts, and terminal scraping as the answer, plus the flaws only the skill's rules catch: a session started in the home directory, a posted path taken from the agent's output, an allowlist by display name checked once, and a channel approval tied to no request id, each with a fix. |
| `long-running-operation` | From an incident note: fixes lost replies after a restart, a blocked agent found only by timeout, and a session whose context grew too long, with state that survives rotation. |
