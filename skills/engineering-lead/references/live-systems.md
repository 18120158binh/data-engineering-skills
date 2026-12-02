# Live systems

Read this when the task changes or watches a running system (a cluster, a database, a controller that applies Git), especially one other people also operate. It covers four things that went wrong in one production run: a session that resumed into a changed world, lanes that together overloaded a shared component, a second operator acting on the same system, and a monitor that stopped without anyone noticing.

## Contents

- [Resuming into a live system](#resuming-into-a-live-system)
- [Shared dependency headroom](#shared-dependency-headroom)
- [Another operator on the same system](#another-operator-on-the-same-system)
- [One standing monitor](#one-standing-monitor)

## Resuming into a live system

A session that resumes after a reset, a handoff, or a long wait finds the state file describing the world as it was. Before acting on it:

1. **Find what is already running.** List background loops, watchers, and monitors (`ps`, the runtime's task list, `workers.py list`) and compare them with the ones the state records. Re-arm a recorded monitor only after confirming no copy of it runs; two copies double the load and the alerts.
2. **Read what changed since**, with small, spaced reads. Check the system's change log or the external-change record (see below), Git history of the deploy source, and the system's own events since the state's last update.
3. **Supersede stale instructions in writing.** When an instruction in the state no longer holds (for example "controller paused" after someone turned it back on), add a dated line that names the line it supersedes and what holds now. Do not silently act against it, and do not delete it.

**Why**: in one run the state still said "controller paused" after another operator had turned it back on; a lead acting on that line would have worked against a deliberate change, and re-arming a monitor without checking would have run two copies. **The test**: for each instruction in the state, is it still true, and if not, which dated line says so?

## Shared dependency headroom

Before switching on anything that adds load to a shared dependency (the API server or control plane, a database, a message bus, a node pool), check its headroom on stored metrics: memory available and swap, CPU and I/O wait, request latency and rate. Count every lane's planned load together, not each one alone; parallel lanes switching on in the same hour add up. A change that is small for its lane can still be the one that tips a component already near its limit.

Record the baseline next to the change, and stop switching on when headroom is below the margin the repository or the owner sets. When the dependency belongs to someone else, its headroom is their decision: report the numbers and ask.

**Why**: in one run, turning a controller back on added about a quarter to the API server's request rate on control-plane nodes that were already swapping. About 90 minutes later, together with unrelated node restarts by someone else, nodes stopped reporting. The change looked small on its own. **The test**: what was the shared component's headroom before this change, and which other changes landed on it in the same window?

## Another operator on the same system

When someone else (a person or their agents) also acts on the system:

- **Identify actors.** Record each change you observe with its time and, when known, who made it; mark it as unknown otherwise. Ask the user rather than guess.
- **Record, never fight.** Do not revert, re-apply, or "fix" a change you did not make, even when it contradicts your plan or state. A deliberate human action outranks the run's state.
- **Freeze or monitor-only on request or on an incident.** In monitor-only mode the run reads, records, and alerts; it changes nothing live, and the state says so at the top.
- **Align before recovery.** Recovery actions and the final cause analysis wait until the other operator and the user agree on who does what. Write the proposal and the evidence; do not race them.
- **Build on their work.** When their change supersedes yours (for example an open PR doing the same thing), close yours with a note pointing at theirs.

**Why**: during an incident another operator restarted nodes; after the user ordered the controller stopped, that operator turned it back on and merged a change that superseded the run's own PR. Without a shared record, the run would have reverted or duplicated that work. **The test**: for each change on the system since the run started, does the record say who made it, and did the run stay out of it?

## One standing monitor

Watching a live system uses one standing monitor, not ad hoc loops. This system monitor is separate from the `watch.py` PR and worker watchers and does not replace them; both run.

- **Two tiers of threshold.** Critical conditions (a node down, quorum at risk, the service's health check failing) alert at once; warnings (memory low, latency high, restarts) alert after two consecutive checks, so one noisy sample does not page anyone.
- **Persisted in a file.** The monitor's exact start command, its process or task id, its thresholds, and the baselines it compares against (including known failures that are not alerts) live in a monitoring file in the task's state folder. The state points to it.
- **Re-armed after every wake.** When the monitor exits, read its last alerts, handle them, then restart it with the recorded command after checking no copy runs. A resumed session does the same first.
- **Light on the system.** Spaced reads of stored data; no tight watch loops on a component that is already under pressure.

**Why**: a monitor that exits on an alert and is not restarted watches nothing, and one whose command lived only in a lost session cannot be restarted the same way. **The test**: where is the command that restarts the monitor, and is exactly one copy running now?
