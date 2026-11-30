# Operations

How the bridge runs for weeks without losing a reply. Each rule names the failure it prevents.

## Route config

One file holds every route. An illustrative shape, not a schema:

```yaml
owner: U0OWNER            # user ID, never a display name
users:
  U0EXAMPLE1: [reader]
  U0EXAMPLE2: [reader, operator]
routes:
  - name: ask-data
    match: { channel: C0EXAMPLE }
    target: data-reader          # a Herdr agent name
    prefix: "/data-question"     # slash skill or prompt prefix
    roles: [reader]
    timeout_minutes: 15
    concurrency: 1
  - name: ops
    match: { dm: true, prefix: "!ops" }
    target: ops-worker
    roles: [operator]
    timeout_minutes: 30
    concurrency: 1
limits: { max_chars: 4000, queue: 20, per_user_per_hour: 30 }
```

- **Validate the whole file at start, and refuse to start on any error**: an unknown match type, a target Herdr does not list, a role nobody has, a route without roles, a missing owner. **Why**: a bridge that starts half-configured fails one route at a time, in front of users.
- **Match each message to exactly one route, and refuse a message no route matches.** **Why**: a fallback route becomes the route every message lands in, with its permissions.
- **Reload the config only by restart, or by a reload that validates first and keeps the old config on error.** **Why**: a broken edit should not take down a working bot.

## Supervisor and reconnect

- **Run the bridge under a supervisor, for example a systemd user unit with `Restart=on-failure`.** **Why**: a bridge started in a terminal dies with the terminal or the first crash, and nobody notices until someone asks why the bot is quiet.
- **Reconnect on disconnect with backoff, and log each reconnect.** **Why**: Socket Mode connections drop on network changes and sleep; without reconnect the bot is silently dead.
- **Keep the bridge's tokens in the supervisor's environment file or secret store, readable only by the owner.** See [security.md](security.md#secrets).

## Pending requests survive a restart

- **Persist each request before submitting it: request id, chat event id, route, chat thread, user, target, deadline, state.** Dedupe new events against this store. Use a small file per request or a local database, written atomically. **Why**: what is only in memory is gone after a restart, and the user waits forever.
- **On start, read the pending requests and act on each**: post the outbox file if it exists, keep waiting if the deadline has not passed, post a timeout reply if it has. **Why**: the agent may have finished while the bridge was down; the answer is already in the outbox.
- **Never resubmit a request after a restart without the owner's say.** **Why**: the agent may have done half of it; running it again can repeat a write.

## Health check before submitting

- **Before each submit, check with `herdr agent list` (or the equivalent status call) that the target exists and is not `blocked`.** **Why**: a prompt sent to a blocked agent lands behind a permission prompt and waits until the timeout.
- **Tell the user plainly when the agent is busy, blocked, or down**, with the place in the queue when there is one. **Why**: a silent wait looks like a broken bot and draws repeated messages.
- **When the agent goes `blocked` during a request, DM the owner** (see [security.md](security.md#approvals)) **and tell the user the request waits for approval.**

## Queues and timeouts

- **Send one request at a time to each session unless the route allows more; queue the rest in arrival order.** **Why**: two prompts typed into one session mix their context and their answers.
- **When the deadline passes without an outbox file, post a timeout reply with the request id, and keep watching for a late file for a set grace period.** **Why**: the user learns something went wrong, and a late answer still reaches them.
- **Do not take the next request for a session until the current one is answered, timed out, or cancelled by the owner.**

## Rotate a session whose context grows long

- **Rotate a session when its context is long, at a quiet moment between requests**: tell it to write a state file (its open work, what it learned that later requests need, nothing secret), start a fresh session with the same name and the same agent instruction, and have it read the state file first. **Why**: a long context makes the agent slower, costlier, and more likely to lose its instructions, including the outbox contract and its limits.
- **Keep durable state in files, not in the session's memory**: the pending-request store, the audit log, the state file, and the outbox. **Why**: the session is replaceable; anything only it remembers is lost at rotation or crash.
- **Never rotate with a request in flight.** Drain the session's queue first, or hold new requests until the new session is up.

## Logs and audit

- **Keep an operational log (connects, reconnects, health, timeouts) separate from the audit log (who asked what).** **Why**: the audit log must stay small and readable after an incident; mixing them buries it.
- **Rotate both, and never write tokens or full payloads to either.**
