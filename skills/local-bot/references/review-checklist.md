# Build steps and review checklist

## Build steps

1. Write the contract: routes, users and roles, each session's permissions, timeouts, and the replies for busy, blocked, down, and late. Get the owner's confirmation.
2. Write the route config and its validation. Start fails on any error.
3. Write the chat adapter: receive a message, post a reply, DM the owner. Socket Mode, no inbound port.
4. Write the bridge loop: receive, authorize, dedupe, rate limit, queue, persist, health check, submit with an argument list, wait for the outbox file, redact, post, audit.
5. Start each session from a clean environment with its narrow permissions and the instruction from [agent-contract.md](agent-contract.md).
6. Put the bridge under a supervisor with its tokens in a secret store or a protected environment file.
7. Test on the real path, as SKILL.md step 7 says.

## Review checklist

Go through each item against the code and config. For each failure, give the file and line or config key, the rule, what it allows, and the fix.

**Severe: fix before it runs again**

- [ ] A chat token is readable by the agent: in its environment, its working directory, the config, the prompt, or the repository.
- [ ] Chat text reaches a shell: an f-string or concatenation passed to `shell=True`, `os.system`, `sh -c`, or backticks.
- [ ] No allowlist, an allowlist by display name, or a check that runs only once per connection.
- [ ] The bridge answers permission prompts or sends keys to the agent's terminal, other than a single yes or no for an owner approval command sent in a DM, naming a live request id, while the session is still blocked on that same prompt.
- [ ] The answer is scraped from the terminal (`herdr agent read`) instead of read from the outbox file.
- [ ] The outbox path comes from the agent's output or from chat, or request ids are not validated.
- [ ] An inbound port is open without signature verification.

**High: fix in this change**

- [ ] Chat text is passed without a frame naming sender, route, and request id, or without a length cap.
- [ ] One session with write permissions serves a read-only route, or routes of different trust share a session.
- [ ] The owner's ID or the allowlist can be changed from chat.
- [ ] No approval step for writes to external systems, or approvals accepted from anyone but the owner.
- [ ] Tokens or full payloads are logged.
- [ ] No redaction before posting the outbox file.

**Operations**

- [ ] No dedupe by event id, dedupe that forgets the ids at restart, no rate limit, or an unbounded queue.
- [ ] No supervisor, no reconnect.
- [ ] Pending requests live only in memory; a restart loses them or resubmits them.
- [ ] No health check before submitting; a blocked agent is found only by timeout.
- [ ] No timeout reply.
- [ ] Two requests can be typed into one session at once.
- [ ] No session rotation, or rotation that loses state or runs with a request in flight.
- [ ] No kill switch, no audit log.
- [ ] The config is not validated at start.
