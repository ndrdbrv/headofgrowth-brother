# Head of Growth — Outreach Automation

Fully automated cold outreach system running on OpenClaw. Sends personalised cold emails and LinkedIn messages from a CSV of prospects, tracks all activity back to the CSV, and runs on a daily schedule with no manual input.

## What It Does

- **200 cold emails/day** — 4 batches of 50, spread across the day
- **17 LinkedIn connection requests/day** with personalised notes
- **Automatic follow-ups** — Email 2 after 4 days, Email 3 after 10 days
- **LinkedIn DM sequence** — 3 DMs to accepted connections
- **Accept monitoring** — Checks for new LinkedIn accepts 4x/day
- **Daily report** — Summary of all activity at 5 PM
- **Dedup safety** — Checks CSV before every send, never emails the same person twice

---

## Prerequisites

1. **OpenClaw** installed and running (LaunchAgent or manual start)
2. **OpenClaw browser** logged into Gmail and LinkedIn (do this once manually)
3. **Python 3** available at `/usr/bin/python3` or on PATH

---

## Setup

### 1. Prepare your prospects CSV

Fill `workspace/prospects_template.csv` with your prospects and save it to:

```
~/.clawdbot/workspace/prospects.csv
```

Set `status = new` for all rows. Everything else starts empty — the system fills it in.

**Required columns:** `first_name`, `last_name`, `email`, `company`, `status`

**Optional (for personalisation):** `title`, `market`, `linkedin_url`

**Leave empty (auto-filled):** all `_sent_at`, `_accepted_at`, `replied_at` columns

### 2. Copy the workspace scripts

```bash
cp workspace/update_prospect.py ~/.clawdbot/workspace/
cp workspace/gmail_scanner.py ~/.clawdbot/workspace/
cp workspace/meta_ads.py ~/.clawdbot/workspace/
```

### 3. Fill in your details in cron-jobs.json

Open `cron-jobs.json` and do a **find & replace** for each placeholder:

| Placeholder | Replace with |
|-------------|-------------|
| `{YOUR_NAME}` | Your full name |
| `{YOUR_TITLE}` | Your job title |
| `{YOUR_COMPANY}` | Your company name |
| `{YOUR_PITCH}` | One-line description of what your company does |
| `{YOUR_EMAIL_BODY}` | Your cold email body (2-3 sentences) |
| `{YOUR_PERSONALIZED_OPENER}` | Opening sentence referencing their situation |
| `{YOUR_FOLLOWUP_2_BODY}` | Short follow-up (1-2 sentences) |
| `{YOUR_FOLLOWUP_3_BODY}` | Final breakup message (1 sentence) |
| `{YOUR_CONNECT_NOTE}` | LinkedIn connect note ending (fits 300 char limit) |
| `{YOUR_DM1_OPENER}` | First DM opening line |
| `{YOUR_DM2_BODY}` | Second DM body |
| `{YOUR_DM3_BODY}` | Final DM body |
| `{YOUR_CALENDLY}` | Your Calendly link |
| `{YOUR_WEBSITE}` | Your website URL |
| `{YOUR_GMAIL}` | Your Gmail address |

### 4. Generate UUIDs for job IDs

Replace the placeholder IDs in `cron-jobs.json` with real UUIDs:

```bash
for i in {1..9}; do uuidgen | tr '[:upper:]' '[:lower:]'; done
```

Replace: `EMAIL_OUTREACH_1_ID`, `EMAIL_OUTREACH_2_ID`, `EMAIL_OUTREACH_3_ID`, `EMAIL_OUTREACH_4_ID`, `EMAIL_FOLLOWUP_ID`, `LINKEDIN_CONNECT_ID`, `LINKEDIN_DM_ID`, `LINKEDIN_ACCEPT_CHECK_ID`, `DAILY_REPORT_ID`

### 5. Install the cron jobs

```bash
cp cron-jobs.json ~/.openclaw/cron/jobs.json
```

### 6. Verify

```bash
openclaw cron list --all
```

You should see all 9 jobs listed and enabled.

---

## Schedule (Weekdays, London Time)

| Time | Job | What It Does |
|------|-----|-------------|
| 09:00 | linkedin-accept-check | Check for new accepts |
| 09:30 | email-outreach-1 | Send up to 50 cold emails |
| 11:00 | linkedin-connect | Send 17 connection requests |
| 11:30 | email-outreach-2 | Send up to 50 cold emails |
| 12:00 | linkedin-accept-check | Check for new accepts |
| 13:00 | linkedin-dm | DM accepted connections |
| 14:00 | email-followup | Send email 2 & 3 follow-ups |
| 14:30 | email-outreach-3 | Send up to 50 cold emails |
| 15:00 | linkedin-accept-check | Check for new accepts |
| 16:30 | email-outreach-4 | Send up to 50 cold emails |
| 17:00 | daily-report | Daily summary |
| 18:00 | linkedin-accept-check | Check for new accepts |

---

## Limits

- **Email:** Stay under 200/day from a personal Gmail. Warm up gradually — start at 50/day, increase week by week.
- **LinkedIn connects:** 17-20/day max to avoid restrictions.
- **LinkedIn DMs:** No hard limit, keep it reasonable (under 50/day).

---

## Managing Jobs

```bash
# List all jobs
openclaw cron list --all

# Disable a job
openclaw cron disable JOB_ID

# Enable a job
openclaw cron enable JOB_ID

# Force-run a job now (for testing)
openclaw cron run JOB_ID
```

---

## Gmail Scanner (Bounce & Reply Detection)

Scans your Gmail inbox for bounces and replies, then updates the CSV automatically.

**Setup:**
1. Go to Google Cloud Console → create a project → enable Gmail API → download `credentials.json`
2. Place `credentials.json` in `~/.clawdbot/workspace/`
3. Set your email: `export SENDER_EMAIL='you@gmail.com'`

**Run:**
```bash
export SENDER_EMAIL='you@gmail.com'
python3 ~/.clawdbot/workspace/gmail_scanner.py
```

First run opens a browser for OAuth. Token is saved to `gmail_token.json` — subsequent runs are automatic.

---

## Meta Ads (Optional)

Upload your prospect list as a Meta Custom Audience and run targeted ads alongside your outreach.

**Setup:**
```bash
export META_ACCESS_TOKEN='your-long-lived-token'
export META_AD_ACCOUNT_ID='act_XXXXXXXXX'
export META_PAGE_ID='XXXXXXXXX'
export META_INSTAGRAM_ACCOUNT_ID='XXXXXXXXX'
export YOUR_WEBSITE='https://yourwebsite.com'
export AD_MESSAGE='Your ad copy here'
```

**Commands:**
```bash
# Upload prospect emails as Custom Audience
python3 ~/.clawdbot/workspace/meta_ads.py upload-audience

# Create a campaign (starts PAUSED)
python3 ~/.clawdbot/workspace/meta_ads.py create-campaign --name "Prospect Retargeting" --daily-budget 20

# Upload ad creatives from a folder
python3 ~/.clawdbot/workspace/meta_ads.py upload-creative --folder ~/creatives/

# List campaigns
python3 ~/.clawdbot/workspace/meta_ads.py list-campaigns

# View performance stats
python3 ~/.clawdbot/workspace/meta_ads.py status
```

---

## Troubleshooting

**Jobs showing as "error":** Check if OpenClaw gateway is running (`ps aux | grep openclaw`). Restart if needed.

**Gmail limit warning:** Reduce batches from 50 to 25. Disable some email-outreach jobs until your account warms up.

**LinkedIn CAPTCHA:** The agent will stop and report. Wait 24 hours before re-enabling LinkedIn jobs.

**CLI timeout on `cron run`:** Normal — the CLI times out but the job keeps running. Check `jobs.json` for `runningAtMs` to confirm it's active.

**Dedup check:** Every email job re-reads the CSV before sending to make sure a prospect hasn't already been emailed in a previous session. Safe to run overlapping jobs.
