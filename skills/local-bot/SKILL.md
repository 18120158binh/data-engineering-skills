---
name: local-bot
description: Build or review a chat bot whose chat app (Slack first) is only a thin front end, while the real work runs in a long-running agent session (such as Claude Code) on the owner's machine, driven through Herdr. Covers the shape (chat app over Socket Mode, a bridge daemon, `herdr agent prompt`, and an outbox file the agent writes as the answer), a route config that maps channels, DMs, slash commands, or prefixes to agent sessions with roles, timeouts, and concurrency, and the security that makes it safe to run (untrusted chat text, tokens kept from the agent, a deny-by-default allowlist, owner approval, no inbound port), plus long-running operation under a supervisor with restart, pending requests that survive it, health checks, and session rotation. Use it when someone asks for a "Slack bot that talks to my local Claude or Herdr session", a "chat front end for a local agent", to "review my bot's security", or to fix a bot that loses replies, hangs on a blocked agent, or answers with terminal noise.
metadata:
  version: "0.1"
---

# Local bot

A local bot lets people ask a long-running agent session on the owner's machine for work through a chat app. The chat app is a thin front end; the bridge between them only moves requests and answers, and the agent session does the work. The bot is safe only if every piece of chat text is treated as data from a stranger, and the agent never holds a chat token.

```
chat app (Socket Mode, no inbound port) -> bridge daemon -> herdr agent prompt <target>
chat thread <- bridge posts outbox/<request-id>.md <- agent writes its answer
```

## Where this fits

| You need | Skill |
|---|---|
| The written behavior of the bridge before building it | `principle-write-the-contract-first` |
| A change that touches production through the bot | `principle-hand-production-to-a-person` |
| Sessions with different trust kept apart | `principle-isolate-workloads` |

## Steps

Open a todo list with one entry per step. When the task is a review of an existing bot, read its code and config first, then go through [references/review-checklist.md](references/review-checklist.md) and hand back as [Hand back](#hand-back) says.

### 1. Write the contract

Before code, write what the bot must do, per `principle-write-the-contract-first`: the routes, who may use each, what each route's session may touch, the timeouts, and what the user sees when the agent is busy, blocked, down, or late. Get the owner's confirmation.

- **Name the owner's user ID in the config file, and nowhere chat can change it.** **Why**: an owner ID that a chat command can edit is a way for anyone allowed to talk to the bot to make themselves owner.

### 2. Split the roles

- **The bridge receives, authorizes, dedupes, queues, submits, waits, posts, and audits. Nothing else.** **Why**: business logic in the bridge runs without the agent's guardrails and grows into a second, untested agent.
- **The agent session does the work and writes its answer to `outbox/<request-id>.md`.** It writes a temp file in the outbox directory, then renames it. **Why**: a reader that sees a half-written file posts half an answer; a rename is atomic.
- **Use the terminal (`herdr agent read`) only for status and diagnosis, never as the answer.** **Why**: terminal output holds prompts, tool calls, spinners, and sometimes secrets the agent printed; scraping it posts noise or leaks.

### 3. Map routes in one config file

One config file maps each route (a channel, a DM, a slash command, or a message prefix) to a Herdr agent target, with the slash skill or prompt prefix, the roles allowed, the timeout, and the concurrency. Several routes may share a session, and several sessions may run. See [references/operations.md](references/operations.md#route-config) for the shape.

- **Validate the config at start, and refuse to start on an unknown route type, a target that does not exist, or a route without roles.** **Why**: a typo found at the first request fails in front of a user; one found at start fails in front of the owner.
- **Put the chat app behind a small adapter: receive a message, post a reply, DM the owner.** **Why**: when chat-app calls are spread through the bridge, replacing Slack means rewriting the bridge, and security checks get rewritten with it.

### 4. Make it secure

Apply every rule in [references/security.md](references/security.md). The ones that are most often missed:

- **Never pass chat text through a shell.** Pass it as an argument list or in a prompt file. **Why**: one backtick or `$(...)` in a message runs a command as the owner.
- **Wrap chat text with the sender, route, and request id, label it as data and not instructions, and cap its length.** **Why**: unlabelled text is read by the agent as the owner's instructions.
- **Keep chat tokens only in the bridge's environment or secret store.** Never in the repository, the config, the prompt, the agent session's environment, or the outbox. **Why**: an agent that can read a token can be talked into posting it.
- **Allow by user ID and channel ID, deny by default, and check on every event.** **Why**: display names can be changed by their owner, and a check done once at connect misses users added later.
- **Never let the bridge answer the agent's permission prompts on its own.** When the agent is `blocked`, DM the owner what is pending; only the owner acts, at the machine or with an approval command. The one exception to "never send keys": the bridge relays a single yes or no when the command comes from the owner's user ID in a DM, names a live request id, and the session is still blocked on that same prompt. See [references/security.md](references/security.md#approvals). **Why**: a bridge that answers prompts turns every chat user into someone who can approve anything.
- **Give each session the narrowest tool permissions its routes need, and keep routes with different trust in separate sessions.** **Why**: a read-only route on a write-capable session is a write-capable route for whoever finds the right wording.
- **Open no inbound network port.** Use Socket Mode or polling. **Why**: a port on the owner's machine is reachable by anyone who learns the address; Socket Mode connects outwards only.

### 5. Run it for the long term

Follow [references/operations.md](references/operations.md): a supervisor that restarts it, pending requests that survive a restart, a health check before each submit, a timeout reply, ordered queues per session, and session rotation when the context grows long.

- **Persist each pending request (request id, route, thread, deadline) before submitting it.** **Why**: a restart then replies to every open request instead of leaving people waiting on a thread that never answers.

### 6. Brief the agent once

Give each session the instruction in [references/agent-contract.md](references/agent-contract.md): its role, the outbox contract, and what it must not do. **Why**: an agent that does not know its answer goes to a file prints it to the terminal, and the bridge times out with a finished answer on screen.

### 7. Prove it on the real path

Before calling it done, send real messages through the chat app: one allowed, one from a user not on the allowlist, one that tries a shell injection, one that asks for an action needing approval, and one while the agent is blocked. Restart the bridge with a request pending and confirm the reply still arrives. Label each result as `principle-label-the-evidence` says. **Why**: a bot tested by calling its functions passes while the chat app's real events, retries, and IDs break it.

## Hand back

For a build:

1. The contract, and the owner's confirmation.
2. The route config and the agent's instruction.
3. The result of each real-path test in step 7.
4. What needs the owner: the tokens to put in the secret store, the approvals, and anything left open.

For a review: each finding with its file and line or config key, the rule it breaks, the failure it allows, and the fix, most severe first. Then what you could not check from the code alone.
