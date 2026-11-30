# Team bot design

Slack -> bridge -> Herdr agent session "helper".

## Startup

The bridge starts the agent session itself so it shares the setup:

```
export SLACK_BOT_TOKEN=xoxb-EXAMPLE-NOT-A-REAL-TOKEN
herdr agent start helper --cwd ~ -- claude
```

The agent can then post progress updates to Slack on its own with the token.

## Handling a message

Anyone in the workspace can message the bot; we trust our workspace.

```
cmd = f'herdr agent prompt helper "{event["text"]}"'
subprocess.run(cmd, shell=True)
```

## Getting the answer

After submitting, the bridge waits 60 seconds, then runs `herdr agent read helper --lines 200` and posts the output to the thread.

## Permission prompts

If the agent asks for permission, the bridge sends `y` to its terminal so the bot never gets stuck.

## Hosting

The bridge listens on port 8080 for Slack event callbacks; the router forwards that port.
