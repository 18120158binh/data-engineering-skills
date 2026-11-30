# Bot problems this month

Our bot: Slack (Socket Mode) -> bridge -> Herdr agent session "analyst". The agent writes answers to outbox/<request-id>.md; the bridge posts them. The bridge keeps its queue of pending requests in a Python list.

1. Monday: the laptop rebooted for an update. Three people had asked questions in the ten minutes before. None got an answer. Two of the answers were later found in the outbox directory.
2. Wednesday: the agent stopped at a permission prompt to read a file outside its folder. The bridge kept submitting new questions into the session. Every request timed out after 15 minutes; nobody knew why until the owner looked at the terminal that evening.
3. Thursday: after two weeks of the same session, answers got slow, and the agent began writing answers to the terminal instead of the outbox. Restarting the session fixed it, but it forgot which tables people had asked it to keep an eye on.
4. The bridge is started by hand in a terminal tab.
