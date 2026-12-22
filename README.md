# TDS Project 2 agent

Answers @tdsiitmbot from your own Telegram account, on GitHub Actions, while your laptop is off.

## Setup (Windows PowerShell, about 15 minutes)

1. **Telegram keys.** Sign in at https://my.telegram.org, open *API development tools*, create an app with any name,
   and keep `api_id` and `api_hash` open. In Telegram, send `/notifications on` to @tdsiitmbot.

2. **Create the repo.** Unzip this folder to `C:\tds-p2-agent`, then:

   ```powershell
   cd C:\tds-p2-agent
   git init -b main; git add .; git commit -m "TDS P2 agent"
   gh repo create tds-p2-agent --public --source . --push
   ```

   It has to be public: private repos get about 33 free hours of Actions a month. Secrets stay hidden.

3. **Log in to Telegram.** The code arrives inside Telegram. Type it only into this window.

   ```powershell
   pip install -r requirements.txt
   python login.py
   ```

4. **Claude and phone alerts.** Each `gh` command asks you to paste a value.

   ```powershell
   claude setup-token
   gh secret set CLAUDE_CODE_OAUTH_TOKEN
   gh secret set NTFY_TOPIC
   ```

   `NTFY_TOPIC` is the topic your ntfy app already follows.

5. **Start.**

   ```powershell
   gh workflow run agent.yml
   ```

   After about 2 minutes, Saved Messages in Telegram shows "Agent online".

6. **Test.** Send `/test_agent` to @tdsiitmbot from your phone. Within a minute it should be answered, with
   "Correct" from the bot. Then close your laptop.

## What it does

| Question | Behaviour |
|---|---|
| Hash tasks: "Agent, are you awake?", `/test_agent` | Solved in code, no Claude needed |
| Agent Relay | Posts your fragment in the group, waits for the other two, submits. Never makes one up |
| Anything else closing within 6 hours, or arriving at night | Claude solves it, submits, follows confirmations, retries if wrong |
| Closes in more than 6 hours | Alerts you, then answers 3 hours before the deadline if you haven't |
| No visible deadline, daytime | Alerts you, then answers after 30 minutes |
| Split the Marks | Only alerts you |
| Attendance | Left alone |

It never replaces an answer you already gave, and stays out of the way for 5 minutes after you type in the bot chat.
It checks `/games` every 15 minutes and runs a live `/test_agent` at about 10:30 PM every night.

## Controls (type in Telegram Saved Messages)

`agent status` · `agent test` · `agent games` (check now) · `agent pause` · `agent resume`

Edit `rules.md` and push to change how it answers. The new rules apply from the next run.

## If something breaks

- **No "Agent online":** `gh run list -L 3`, then `gh run view <ID> --log-failed`.
- **"Telegram login failed":** run `python login.py` again, then `gh workflow run agent.yml`.
- **"NOT answered" alert:** usually the Claude usage limit. Answer that one yourself.
- **Stop it for good:** `gh workflow disable agent.yml`, cancel the running run, then in Telegram go to
  *Settings > Devices* and end "TDS P2 agent".

## Good to know

- `TG_SESSION` gives full access to your Telegram account. Don't add collaborators to this repo, and don't use the
  same session anywhere else: Telegram cancels a login used from two places.
- Claude runs as a separate Linux user that can't read the Telegram login. It can see its own Claude token.
- Optional: `gh secret set SOLVER_GH_PAT` lets Claude publish to GitHub if a question needs it. Use a fine-grained
  token limited to one empty repo.
- GitHub's terms don't really cover always-on bots, so Actions could be switched off for the repo.
- About 2 minutes are uncovered every 5.5 hours while runs change over. Questions that arrive then are picked up after.

Tests: `pip install pytest; python -m pytest -q`
