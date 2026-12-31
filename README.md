# JobPilot

An agentic job-search assistant that finds ML/AI internships every morning, scores them against your resume, and tailors an ATS-friendly resume for any job you pick, with you approving every version from Telegram.

Built with **LangGraph**, **LangChain**, **SQLite** and the **Telegram Bot API**, and runs 24/7 on a small Linux server.

---

## What it does

1. **Reads your resume** (PDF) and turns it into structured data with an LLM.
2. **Generates search queries** from your skills and projects.
3. **Scrapes Internshala** (and LinkedIn's public guest search, best-effort) for matching roles.
4. **Retries with new queries** when too few new jobs turn up (up to 3 attempts).
5. **Removes duplicates** and jobs already seen on previous days.
6. **Applies hard filters**: location (city, remote, or unspecified) and minimum stipend.
7. **Scores each job 0–100** against your skills and projects, with a one-line reason.
8. **Sends a Telegram digest** with a **Tailor this** button under each job.
9. On tap, **tailors your resume** for that job, sends the `.docx` with **Approve** / **Edit** buttons, and waits.
10. **Edit** by typing a change ("remove EDA from skills"); **Approve** marks the job and sends the apply link.

It also **alerts you** on Telegram if the Internshala scraper returns nothing, so a site change never fails silently.

---

## Architecture

Two LangGraph graphs share one SQLite database, connected by an always-on Telegram bot.

```mermaid
flowchart LR
    subgraph Discovery["Discovery graph (main.py, daily via cron)"]
        A[parse_resume] --> B[structure_resume] --> C[generate_queries] --> D[search_jobs] --> E[dedupe]
        E -->|fewer than 10 new, under 3 tries| C
        E --> F[hard_filter] --> G[score_fit] --> H[notify_telegram]
    end

    subgraph Approval["Approval graph (approval.py, one thread per job)"]
        T[tailor_node] --> S[send_node] --> W[wait_node<br/>interrupt]
        W -->|edit, under 3 edits| X[edit_node] --> S
        W -->|approve| Z[done_node]
    end

    DB[(jobs.db)]
    CP[(checkpoints.db)]
    BOT[bot.py<br/>Telegram long polling]

    E -- saves jobs --> DB
    G -- saves scores --> DB
    H -- job messages + buttons --> BOT
    BOT -- get_job --> DB
    BOT -- start / resume --> Approval
    Approval -- paused state --> CP
    Z -- status = approved --> DB
```

**Why two graphs?** The daily search runs once and ends. Approval waits for a human for hours, so each job gets its own paused graph (`thread_id` = `source:id`) saved in `checkpoints.db` by LangGraph's `SqliteSaver`. A paused job survives restarts and resumes when you tap a button.

---

## Guardrails against invented content

The LLM only reorders and rewrites. Everything that can be counted is checked in code, because prompt rules alone were not reliable.

| Rule | Enforced by |
| --- | --- |
| No new skills or fake projects | `validate()` compares against the original resume and drops anything not in it |
| No real skill silently dropped | `validate()` appends original skills the LLM left out (not during edits) |
| At most 3 bullets per project | Prompt + slice in `build_final()` |
| Keep concrete details and tense | Prompt + human review at the approval step |
| Original resume never modified | `copy.deepcopy` in `build_final()` |

Removed skills are reported in Telegram so you can see what the LLM tried to add.

---

## Tech stack

- **Orchestration:** LangGraph (`StateGraph`, conditional edges, reducers, `interrupt()`, `SqliteSaver` checkpointer)
- **LLM:** OpenAI `gpt-4o-mini` via LangChain, with Pydantic structured output
- **Scraping:** `requests` + BeautifulSoup
- **Storage:** SQLite (`jobs.db` for jobs and status, `checkpoints.db` for paused graphs)
- **Interface:** Telegram Bot API (inline keyboards, long polling)
- **Documents:** `python-docx`
- **Observability:** LangSmith tracing
- **Deployment:** Ubuntu server, systemd user service for the bot, cron for the daily run

---

## Project structure

```
main.py              Discovery graph: resume → queries → search → dedupe → filter → score → digest
approval.py          Approval graph: tailor → send → wait (interrupt) → edit / done
bot.py               Telegram listener: starts and resumes approval graphs from button taps
tailor.py            tailor(), validate(), build_final(), apply_edit()
resume_docx.py       Builds the ATS-friendly .docx
notify.py            Telegram helpers: send_message, send_document, format_job
db.py                SQLite helpers: save_jobs, update_scores, get_job, set_status
filters.py           Location and stipend filters
scrapers/
  internshala.py     Category page with keyword-search fallback
  linkedin.py        Logged-out guest search, stops on 429/999
migrate.py           One-off schema migration (adds score and data columns)
deploy.sh            rsync to the server + bot restart
```

---

## Setup

### 1. Install

```bash
git clone https://github.com/Devanshi-cmd/applybot.git
cd applybot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
mkdir -p resumes
```

Python 3.10 or newer is required (developed on 3.12).

### 2. Create a Telegram bot

1. Message **@BotFather** on Telegram (check it is the verified account), send `/newbot`, and copy the token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy your chat id.

### 3. Configure `.env`

```
OPENAI_API_KEY=...
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...

# Optional: LangSmith tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=jobpilot
# Only if your LangSmith account is outside the default region, e.g. AWS US:
# LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
```

The bot only answers taps and messages from `TELEGRAM_CHAT_ID`.

### 4. Add your resume

- Put your resume PDF in the project folder and set its file name in `initial_state` in `main.py`.
- Create `resume.json` (the structured resume used for tailoring) and check it by hand: skills, projects with tech stack and bullets, education, achievements, leadership. This file is your source of truth; the tailoring step never adds anything that is not in it.
- Set your filters (location, minimum stipend, internship or job) in `initial_state` in `main.py`.

### 5. Run

```bash
python main.py   # one discovery run: sends the digest to Telegram
python bot.py    # keep running: answers Tailor / Approve / Edit
```

---

## Deployment

On an always-on Linux server:

**Bot (systemd user service)**, `~/.config/systemd/user/jobpilot-bot.service`:

```ini
[Unit]
Description=JobPilot Telegram bot
After=network-online.target

[Service]
WorkingDirectory=/home/<user>/applybot
ExecStart=/home/<user>/applybot/venv/bin/python -u bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now jobpilot-bot
loginctl enable-linger <user>      # keep it running after logout
```

**Daily run (cron)**, server time is UTC, so 03:20 UTC = 08:50 IST:

```
20 3 * * * cd /home/<user>/applybot && /home/<user>/applybot/venv/bin/python main.py >> run.log 2>&1
```

**Updating:** `./deploy.sh` copies code to the server (never the databases) and restarts the bot. Only one copy of `bot.py` may run per bot token; two pollers get `409 Conflict` from Telegram.

---

## Limitations

- **LinkedIn is read-only and best-effort.** It uses the logged-out guest search with very few requests and stops on HTTP 429/999. From server IPs it is often rate-limited. No login, no auto-apply.
- **Scrapers depend on site HTML.** If Internshala changes its markup, the scraper returns 0 jobs and JobPilot sends a warning.
- **Single user.** One resume, one chat, one set of filters.
- Tailoring quality still needs a human look before applying; that is what the approval step is for.

---

## Roadmap

- [ ] Internshala auto-apply (Playwright) after approval
- [ ] Detect the same job posted under different IDs or on both sites
- [ ] Read eligibility (graduation batch) from the job detail page
- [ ] Web dashboard: upload any resume, multi-user with per-user jobs and filters

---

## Responsible use

JobPilot is for personal use. It keeps request rates low, sleeps between queries, never logs in to LinkedIn, and only applies after explicit approval. Respect each site's terms of service.
