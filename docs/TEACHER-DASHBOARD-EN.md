# Teacher guide — install and operate the JuiceLab dashboard

> Version française : [TEACHER-DASHBOARD-FR.md](./TEACHER-DASHBOARD-FR.md).

> Audience: a teacher who wants to deploy the JuiceLab dashboard on their own machine (laptop, VM, or VPS) to follow a student cohort in real time.

> Student-side install: [STUDENT-INSTALL-EN.md](./STUDENT-INSTALL-EN.md).

---

## 1. What the dashboard does

The JuiceLab dashboard is a Flask service (default port `5000`) that :

- ingests events POSTed by student JuiceLab overlays (challenge solved, hints consumed, journal written, quiz answered, flag verified)
- aggregates them in a local SQLite file (`data/dashboard.sqlite`)
- exposes a cohort matrix (who did what) as HTML + JSON + CSV
- manages cohorts (create, rename, delete, purge orphans)
- cryptographically verifies challenge flags (HMAC-SHA1 over the challenge name with the CTF key shared between Juice Shop and the dashboard — full setup in [section 5bis](#5bis-vital--juiceshop_ctf_secret-flag-verification))

No student accesses the dashboard : everything is gated by a `teacher_token` cookie issued from `DASHBOARD_TEACHER_TOKEN`.

The UI opens on a **light theme** by default (readable in a classroom, on a projector). A **light / dark** toggle sits in the topbar, right next to the language switch; the choice is persisted per browser (`localStorage`).

![Cohort matrix in dark theme](img/prof-dashboard-dark.png)

### 1.1 Topology: one central dashboard for several products

The dashboard is deployed **once**. JuiceLab **and** PwnzzAI are both **clients** pointing at it via `JUICELAB_DASHBOARD_URL`; neither embeds nor re-deploys the server. One instance, one SQLite database, one unified cohort matrix. Topology, details and anti-patterns: [DASHBOARD-CENTRAL.md](./DASHBOARD-CENTRAL.md).

---

## 2. Prerequisites

| Tool | Min version | Notes |
|---|---|---|
| Docker Desktop / Docker Engine | 24+ | recommended for production |
| Docker Compose v2 | bundled | otherwise `sudo apt install docker-compose-plugin` |
| OR Python | 3.10+ | for `python3 app.py` direct (dev / debug) |
| OpenSSL | bundled everywhere | for token generation |
| Network | students must reach `http://<YOUR_IP>:<PORT>` | classroom LAN, VPN, or public VPS |
| RAM | 100 MB free | dashboard alone is very light |

---

## 3. Install — recommended path (Docker)

This is the only maintained path. `python3 app.py` direct = dev / debug only.

### 3.1 Clone

```bash
git clone https://github.com/mo0ogly/juicelab.git
cd juicelab
```

### 3.2 Generate `docker/.env` with strong tokens

The student installer also works for teachers — it bootstraps `.env` cleanly :

```bash
./scripts/install-student.sh -c <COHORT_NAME>
# e.g. ./scripts/install-student.sh -c ANSSI
```

What it does for your dashboard :

- copies `docker/.env.example` → `docker/.env`
- generates `TEACHER_ADMIN_TOKEN` + `DASHBOARD_TEACHER_TOKEN` via `openssl rand -hex 16` (32 chars)
- preserves any token already valid (idempotent)
- runs `docker compose --env-file .env up -d --build`
- waits for `http://127.0.0.1:3000/` and `http://127.0.0.1:5000/api/health`
- prints both tokens in the recap

> **Note: the installer ALSO starts a local Juice Shop**, since it's designed for a student laptop. If you only want the dashboard on the teacher machine (no second Juice Shop), edit `docker/docker-compose.yml` and comment the `juiceshop` service BEFORE running the script.

### 3.3 Verify

```bash
curl http://127.0.0.1:5000/api/health
# expected: {"ok": true, "ts": "..."}

grep DASHBOARD_TEACHER_TOKEN docker/.env
# paste the value into http://127.0.0.1:5000/login
```

---

## 4. Alternative install — Python direct (dev / debug only)

```bash
cd dashboard
pip install -r requirements.txt
export DASHBOARD_TEACHER_TOKEN="$(openssl rand -hex 16)"
export DASHBOARD_PROOF_SECRET="$(openssl rand -hex 16)"
export DASHBOARD_PORT=5050
python3 app.py
```

⚠️ **Classic pitfall**: if you launch `python3 app.py` by hand, **the process does NOT use `docker/.env`**. `docker/.env` is read only by `docker compose --env-file`. A `grep DASHBOARD_TEACHER_TOKEN docker/.env` will give you ONE token, but the Python process will run with ANOTHER (the one you `export`ed in the shell that launched it).

To check what the process actually runs with :

```bash
PID=$(pgrep -f "python3.*app.py")
cat /proc/$PID/environ | tr '\0' '\n' | grep DASHBOARD_TEACHER_TOKEN
```

That value is the one to paste into `/login`.

---

## 5. Full env var reference

All read by `dashboard/app.py`. Put them in `docker/.env` (Docker) or export them in the shell (Python direct).

| Variable | Default | Use |
|---|---|---|
| **`DASHBOARD_TEACHER_TOKEN`** | (empty → 503) | teacher login secret. Min 16 chars, otherwise the dashboard refuses to boot |
| **`DASHBOARD_PROOF_SECRET`** | (empty or < 16 chars → signing disabled, **503**) | HMAC-SHA256 that signs **lab proofs, diplomas AND the student-side proof download** (Juice Shop overlay + PwnzzAI coach). Min 16 chars. See the box below. |
| **`JUICESHOP_CTF_SECRET`** | (empty → flag verify disabled, **503**) | CTF key that validates challenge flags (score-board "Verify flag" button, +10 bonus pts). **Must equal the students' Juice Shop `ctf.key` file.** See the [section 5bis](#5bis-vital--juiceshop_ctf_secret-flag-verification) box. |
| `DASHBOARD_DB` | `./data/dashboard.sqlite` | SQLite file path |
| `DASHBOARD_PORT` | `5000` | HTTP port |
| `DASHBOARD_BIND` | `0.0.0.0` | listen interface. **Production: `127.0.0.1` + reverse proxy** |
| `DASHBOARD_CORS_ORIGINS` | `http://127.0.0.1:3000,http://localhost:3000` | origins allowed to POST (add student ports if different) |
| `DASHBOARD_DEFAULT_COHORT` | (empty) | cohort shown when `?cohort=` is missing |
| `DASHBOARD_LOG_LEVEL` | `INFO` | Python logging (DEBUG/INFO/WARNING/ERROR) |
| `DASHBOARD_HTTPS` | `false` | if `true`: `Secure` cookies + HSTS header |
| `TEACHER_ADMIN_TOKEN` | — | Juice Shop admin secret (purge instances, reset accounts) |
| `JUICELAB_COHORT_ID` | — | default cohort on the Juice Shop overlay side |
| `JUICELAB_DEFAULT_LANGUAGE` | `fr` | overlay UI language |

### ⚠️ VITAL — `DASHBOARD_PROOF_SECRET` (proof and diploma signing)

The dashboard signs lab proofs, diplomas and the "Download proof" button
(Juice Shop overlay **and** PwnzzAI coach) with an HMAC-SHA256 under this
variable.

**Symptom if missing or < 16 chars:** clicking diploma/proof →
`503 diploma signing disabled (DASHBOARD_PROOF_SECRET missing)`, and the
student proof button returns an error.

**Set it once, on the machine that serves the dashboard:**

```bash
# 1. generate a strong secret (>= 16 chars; 64 hex chars recommended)
openssl rand -hex 32
# 2. add it to the Docker .env
echo 'DASHBOARD_PROOF_SECRET=<the_generated_hex>' >> docker/.env
# 3. rebuild (code is baked into the image, not a plain restart)
./scripts/dashboard.sh rebuild
```

**NEVER change it once proofs/diplomas have been signed.** The old secret is
required to verify them (`python dashboard/verify_proof.py`); changing it
makes every already-issued proof unverifiable. Pick it once, back it up
offline.

> Deploy reminder: `docker/.env` is only read by
> `docker compose --env-file`. A hand-launched `python3 app.py` ignores that
> file — the secret must then be `export`ed in the calling shell.

### 5bis. ⚠️ VITAL — `JUICESHOP_CTF_SECRET` (flag verification)

Distinct from `DASHBOARD_PROOF_SECRET`. This key only validates challenge
flags: when a student solves a Juice Shop challenge in CTF mode, the score-board
shows a flag `HMAC-SHA1(challenge_name, ctf.key)`. The student pastes it into the
JuiceLab overlay, which POSTs to `/api/verify-flag`; the dashboard recomputes the
same HMAC with `JUICESHOP_CTF_SECRET` and compares. Match → a `flag_verified`
event + 10 bonus points.

**The key must be IDENTICAL to the `ctf.key` file baked into the students' Juice
Shop image.** The JuiceLab patch enables `ctf.showFlagsInNotifications: true` but
does NOT override `ctf.key`: the image therefore uses the juice-shop repo default
at the pinned commit. Fetch it:

```bash
# default value at the pinned commit (read from the student image or GitHub)
docker run --rm --entrypoint sh juicelab:latest -c 'cat /juice-shop/ctf.key'
# or, with no local image:
curl -s https://raw.githubusercontent.com/juice-shop/juice-shop/3b178fd/ctf.key
```

**Symptom if missing:** the overlay "Verify flag" button shows
`Flag verification disabled (server secret missing)` and `/api/verify-flag`
returns `503 flag verification disabled (JUICESHOP_CTF_SECRET missing)`.

**Set it once, on the machine that serves the dashboard:**

```bash
# 1. add the ctf.key value to the dashboard .env
echo 'JUICESHOP_CTF_SECRET=<ctf.key_content>' >> docker/.env
# 2. rebuild (code is baked into the image, not a plain restart)
./scripts/dashboard.sh rebuild
```

**Verify it is wired:**

```bash
# the container must expose the key
docker exec juicelab-dashboard printenv JUICESHOP_CTF_SECRET
# a wrong flag -> 200 {"valid":false} (NOT 503 = secret is present)
curl -s -X POST http://127.0.0.1:5050/api/verify-flag \
  -H "Content-Type: application/json" \
  -d '{"student_token":"t","cohort_id":"c","challenge_key":"scoreBoardChallenge","challenge_name":"Score Board","flag":"wrong"}'
```

> Both compose files (the flat `docker-compose.yml` AND the `--server` mode
> `docker-compose.dashboard.yml`) forward `JUICESHOP_CTF_SECRET` to the
> container. On an old clone, check the `dashboard` service `environment:` block
> carries the line.

### Generate / check secrets in one command

`./juice.sh secrets` generates and **persists** the missing secrets (`DASHBOARD_TEACHER_TOKEN`, `DASHBOARD_PROOF_SECRET`) into `docker/.env`. It is **idempotent**: a secret that is already valid (>= 16 chars) is NEVER overwritten — otherwise proofs/diplomas already signed would become unverifiable. Run it once before the first build; `./juice.sh build` also calls it automatically.

---

## 6. Drive the dashboard — `scripts/dashboard.sh`

The dashboard code is **baked into the Docker image** (not bind-mounted): a change to a `.py` / `.css` / template requires a **rebuild**, not a plain restart. The SQLite volume survives every sub-command below — none of them destroys data.

### Interactive menu

Run with **no argument**, `scripts/dashboard.sh` shows a numbered menu :

```bash
./scripts/dashboard.sh
```

```
=== JuiceLab dashboard prof ===
  1) update   - git pull + rebuild (deploy an update)
  2) rebuild  - rebuild image (no git pull)
  3) start    - start
  4) stop     - stop
  5) restart  - restart (no rebuild)
  6) status   - state + healthcheck
  7) logs     - follow logs (Ctrl-C to exit)
  0) quit
```

### Direct sub-commands (scriptable)

| Command | Effect |
|---|---|
| `dashboard.sh update` | **`git pull origin main` THEN rebuild** — deploy a code update |
| `dashboard.sh rebuild` | rebuild image + recreate (no git pull) |
| `dashboard.sh start` | start (no rebuild) |
| `dashboard.sh stop` | stop the container |
| `dashboard.sh restart` | stop + start (no rebuild) |
| `dashboard.sh status` | state + healthcheck |
| `dashboard.sh logs` | follow logs (`Ctrl-C` to exit) |
| `dashboard.sh menu` | force the interactive menu |

`update` is the standard path to apply a new commit: it runs `git pull origin main` at the repo root then chains the rebuild. If the repo is already up to date, it still rebuilds to re-apply the image. Every action that (re)starts the container waits for the `healthcheck` before returning.

---

## 7. Persist the dashboard with systemd (LAN / multi-day course)

So that the dashboard survives reboots and restarts on its own, create a systemd user service.

A ready-to-edit template ships at [`scripts/juicelab-dashboard.service`](../scripts/juicelab-dashboard.service). Install it :

```bash
mkdir -p ~/.config/systemd/user
cp scripts/juicelab-dashboard.service ~/.config/systemd/user/
# Edit if your repo lives somewhere other than /home/fpizzi/juice :
$EDITOR ~/.config/systemd/user/juicelab-dashboard.service

systemctl --user daemon-reload
systemctl --user enable --now juicelab-dashboard.service
loginctl enable-linger $USER          # so the service runs even with no open session
journalctl --user -u juicelab-dashboard -f
```

The unit reads `EnvironmentFile=/home/fpizzi/juice/docker/.env`, so `DASHBOARD_TEACHER_TOKEN`, `DASHBOARD_PORT`, etc. stay in a single source of truth.

⚠️ Without `EnvironmentFile=`, systemd would NOT read `docker/.env` — the service would start without a token and give you a 503 on `/login`.

If you prefer the Docker path : replace `ExecStart` and `WorkingDirectory` to call `docker compose --env-file .env up dashboard`.

---

## 8. Network — exposing the dashboard to students

Students must reach `http://<YOUR_IP>:<PORT>`. Three cases :

### Case 1: physical classroom LAN

```bash
hostname -I        # your IP, e.g. 10.200.192.6
```

Make sure the firewall opens the port :

```bash
sudo ufw allow 5050/tcp                                  # Ubuntu/Debian
# or: sudo firewall-cmd --add-port=5050/tcp --permanent && sudo firewall-cmd --reload   # Fedora/RHEL
```

Test from a student laptop :

```bash
curl http://10.200.192.6:5050/api/health
```

### Case 2: VPN (remote students)

You publish on the VPN, students must be on it. Use the VPN IP, not the LAN IP.

### Case 3: public VPS

Read [`docs/VPS_HARDENING.md`](./VPS_HARDENING.md) (HSTS, nginx + Let's Encrypt reverse proxy, `DASHBOARD_BIND=127.0.0.1`). NEVER expose raw Flask on the public internet.

---

## 9. Verify students are arriving

Once your dashboard is up and the message has been sent to students :

```bash
# list ingested events (events table)
docker exec juicelab-dashboard \
  sqlite3 /app/data/dashboard.sqlite \
  "SELECT cohort_id, COUNT(*) FROM events GROUP BY cohort_id;"

# tail logs to see live POSTs
cd docker
docker compose --env-file .env logs -f dashboard
```

### 9.1 Log in to the dashboard (teacher)

1. Open `http://<YOUR_IP>:<PORT>/login` (locally: `http://127.0.0.1:5050/login`).
2. In the "Teacher access token" field, paste the `DASHBOARD_TEACHER_TOKEN` (printed by the installer, or `grep DASHBOARD_TEACHER_TOKEN docker/.env`).
3. The token is stored in an `HttpOnly` cookie; `/logout` removes it.

![Teacher login page](img/prof-login.png)

On first login the dashboard redirects to `/admin/cohorts` to **pick the cohort**
to drive. The list shows, per cohort, the student count and ingested event count.

![Cohort selection](img/prof-cohorts.png)

### 9.2 UI routes

UI :
- `/admin/cohorts` — list / create / purge cohorts
- `/admin/students?cohort=ANSSI` — matrix with one row per student
- `/dashboard?cohort=ANSSI` — aggregate view
- `/admin/session-report?cohort=ANSSI` — end-of-session report (see 9.4)
- `/api/cohorts/ANSSI/csv` — CSV export (auth via `X-Teacher-Token: <token>` header)

The aggregate view gives one row per student, one column per challenge, with the
`solved` / `hints N/5` / `quiz X/100` / `journal` / `flag +10` badges.
Light/dark toggle in the topbar.

![Teacher dashboard — cohort matrix (light theme)](img/prof-dashboard-light.png)

![Teacher dashboard — cohort matrix (dark theme)](img/prof-dashboard-dark.png)

---

> On `/dashboard`, the **Students** indicator counts students **with activity**
> (at least one event), not roster enrolments: `/admin/students` gives the
> total. When the filters hide everyone, the matrix says so and "Clear
> filters" restores it.

**Cohort overview in the matrix** (`/dashboard`):

- **"Cohort" row** under the headers: per challenge, students who solved / are
  in progress / have not started, average hints and average duration. A
  challenge where almost everyone stays "in progress" calls for a group
  explanation.
- **Time pill** in each cell: span between the student's first and last event on
  that challenge, from the student machine's clock. It is not attention time.
- **Enrolled students with no activity**: validated roster students show up in
  the matrix, dimmed, even without any event. The **Students** indicator reads
  "N with activity · M enrolled".

### 9.3 Alerts panel

On `/dashboard`, the **Alerts** panel lists the cohort's unacknowledged alerts:
Blocked, Stuck, Suspected script, Idle, Absent.

- **One row per situation**: identical alerts (same student, same kind, same
  challenge) are grouped. The `×N` counter tells how many alerts the row
  groups, "since …" the date of the first one.
- **OK** acknowledges the whole row at once (`POST /api/alerts/<id>/ack-group`).
  On failure the row stays and a message is shown.
- **No repetition**: while an alert is unacknowledged, the same situation does
  not create another one. Once acknowledged, it can be raised again after
  60 minutes if the situation still holds.
- The student is shown by roster name, otherwise by the start of the token.
- **Automatic closing**: Blocked, Stuck, Idle and Absent describe a situation.
  When it ends (the student resumes, solves, shows up), the alert closes by
  itself and leaves the panel. "Suspected script" is an incident: only the
  teacher closes it.
- **Session**: a student is "in session" when their last event is less than
  240 minutes old (`DASHBOARD_MONITOR_SESSION_MIN`, or key `monitor.session_min` in the
  `DASHBOARD_CONFIG_JSON` file). Out of session, no more Blocked / Stuck / Idle
  alert: a student who left last week is not "idle".
- **Absent**: while at least one student is working (an event newer than
  `idle_min`), every validated roster student with no event in the session is
  flagged Absent.
- **Link with the matrix**: clicking the name in an alert scrolls to the
  student's row. Rows with an alert carry a coloured edge and move to the top,
  most urgent first (Blocked, Stuck, Suspected script, Idle, Absent).

> Databases older than 2026-11-16: the monitor re-created the same alert every
> hour. Those duplicates remain in the database; the panel groups them and one
> click on **OK** acknowledges them all.

### 9.4 Student page, session report, history

**Session**: the dashboard cuts the cohort log into sessions. A session ends
when no student of the cohort sent an event for longer than the alerts
session horizon (240 minutes by default, `DASHBOARD_MONITOR_SESSION_MIN` or
`monitor.session_min`). Two lab sessions a week apart are therefore two
sessions. The cut uses the server clock.

- **Student page** (`/admin/student/<token>?cohort=…`, "Detail" link in the
  matrix): one story per challenge, in the order the student opened them —
  opening, hints (level, cost), solve, flag, quiz, journal — with the time and
  the offset since opening. The summary gives the duration (opening → solve,
  or opening → last event when unsolved) and the hint count. Unsolved
  challenges are expanded. The raw event log is still there, collapsed, at
  the bottom.
- **Progress across sessions** (same page): one row per cohort session,
  missed ones included ("Absent") — newly solved challenges, running total,
  hints, average quiz, link to the report.
- **Session report** (`/admin/session-report?cohort=…&session=N`, "Session
  report" button on the dashboard; without `session`, the latest):
  - **Who to see again**: students with no solve, "stuck" students (a
    challenge left unsolved after `monitor.stuck_hints` hints or more, 5 by
    default, same threshold as the Stuck alert), validated students absent.
  - **Who finished what**: solved and started-unsolved per student.
  - **Challenges to rework**: flagged when fewer than half of the students
    who tried them in the session solved them; least solved first.
  - **Debrief: go over first**: up to three quiz questions under 50 % right
    answers (lowest rate first) with the most chosen wrong answer, and the
    challenge with the highest average hint count per student.
  - **Quiz: answers per question**: for each challenge and Q1-Q3, right
    answer rate, spread of choices A-D (pack options 1-4) and "other" (no
    answer or invalid value), most frequent error. Only each student's first
    submission counts: the quiz shows right/wrong after submitting. Option
    texts stay in the private packs, which the dashboard does not read.
    Computed in `dashboard/item_analysis.py`.
  - **Print** button (print layout, navigation hidden).

Limits: story times come from the student's machine; a session interrupted
by a break longer than the horizon counts as two.
With a small group, quiz rates are a hint for the debrief, not a measure of
question difficulty or of learning.
Since 2026-12-16, Q1, Q2 and Q3 are sent as given: option index for multiple
choice, text for an open question (counted as "other" in this table). Before,
Q2 was forced to a number and an open Q2 would have scored 0; no pack was
affected (330 questions, all multiple choice).

### 9.5 Diplomas

**Diploma** button in the roster (`/admin/diploma/<token>?cohort=…`) and
**ZIP** export (`/api/diplomas.zip?cohort=…`, validated students;
"participation" excluded unless `include_all=1`).

- **Scoring**: each solved challenge is scored as on its proof —
  `min(100, (100 − hints of THAT challenge + quiz) / 2 + 10 if flag)` — and
  the diploma averages them. A solved challenge without quiz counts 0 for the
  quiz; the diploma says how many. Mention: progression ≥ 80 % and final
  score ≥ 70 → très bien; ≥ 60 % and ≥ 60 → bien; progression ≥ 40 % →
  réussite.
- **Issuance**: the first view (or the ZIP) issues the diploma and records
  it. It is then served unchanged: same date, same signature. When the
  student's results changed, the page says so; **Re-issue** creates a new
  diploma, the previous one stays on record. Opening a diploma during the
  lab freezes it: re-issue at the end.
- **Parcours**: only parcours challenges count (progression, averages,
  hints). The list comes from
  `overlay/frontend/src/assets/juicelab/selected_challenges.yml`, copied into
  the Docker image; otherwise `DASHBOARD_PARCOURS_YML=<path>`. Without a
  list, diplomas answer 503 rather than guess the total.
- **Students**: only validated students get a diploma (409 otherwise, page
  and ZIP).
- **Medal**: platinum when the whole parcours is solved and the final score
  is >= 95; otherwise gold (très bien), silver (bien), bronze (réussite);
  participation keeps the seal.
- **Look**: seal in the mention colour, one tagline per mention, and badges
  earned from real results — Full parcours (all solved), No safety net (a
  challenge solved without hint), Flag hunter (a verified flag), Sharp mind
  (quiz >= 90 %), Retro writer (a journal). Page dressing only: not part of
  the signed block.
- **Language**: the diploma is written and signed in the interface language
  at issuance. For the other language: switch language, then **Re-issue**.
- **ZIP**: one file per student, `<mention>_<name>_<token start>.md`; two
  students with the same name no longer overwrite each other.
- **Verification**: `python dashboard/verify_proof.py file.md` (with
  `DASHBOARD_PROOF_SECRET`) prints cohort, mention, progression, final score
  and issuance date. Format `diploma.v2`; earlier `diploma.v1` diplomas still
  verify (their `SCORE_PCT` was the progression).

## 10. Cohort management — typical workflow

### Create a cohort

No need to create it manually : the cohort is created automatically on the first event a student POSTs with `cohort_id: "ANSSI"`. You can also pre-create via `/admin/cohorts` or :

```bash
curl -X POST -H "X-Teacher-Token: <TOKEN>" -H "Content-Type: application/json" \
  -d '{"cohort_id":"ANSSI","label":"M2 ANSSI 2026"}' \
  http://127.0.0.1:5000/api/cohorts
```

Accepted `cohort_id` format : `[a-zA-Z0-9_.-]{1,64}`.

### Student names (display_name)

The roster shows `COALESCE(display_name, student_token)`: with no name a student
appears as their technical UUID. Two ways to fill the name:

1. **Automatic via `-l PRENOM`** — when the student runs
   `./scripts/install-student.sh -d <IP> -c <COHORT> -l Amelie`, the first name
   is sent in the `X-Instance-Label` header on every event. The dashboard
   **promotes that label to `display_name`** on the first ingested event (while
   the name is still empty). No more UUIDs once the student passes `-l`.
2. **Manual** — the `/admin/students?cohort=<COHORT>` screen lets you set / fix a
   name. **A manually set name wins**: a later student label never overwrites it.
   On this screen: unnamed rows are flagged "Unnamed" and sorted last; the
   "Search" field filters by name or token; the Name / Progression / Last
   activity headers sort the table; a rejected or pending student gets an
   **Approve** button instead of **Diploma**.

![Student roster — names auto-filled from -l PRENOM](img/prof-students.png)

> A student launched **without `-l`** has no label to promote → they stay a UUID
> until you name them manually, or they relaunch with `-l PRENOM`. Auto-promotion
> acts on **new** events.

### Approve / block a student (optional)

By default, any `student_token` POSTing an event for a known cohort is accepted (implicit `validated` status).

You can enable the manual approval workflow : see `docs/COHORT_WORKFLOW.md`.

### Purge orphans (test students)

```bash
curl -X POST -H "X-Teacher-Token: <TOKEN>" \
  http://127.0.0.1:5000/api/cohorts/ANSSI/purge-orphans
```

Removes events from student_tokens that are not present in the `students` table (useful after testing).

### Full cohort reset

```bash
curl -X POST -H "X-Teacher-Token: <TOKEN>" \
  http://127.0.0.1:5000/api/cohorts/ANSSI/reset
```

⚠️ **Irreversible.** Wipes events + students for this cohort.

---

## 11. Security — checklist before a real lab

- [ ] `DASHBOARD_TEACHER_TOKEN` ≥ 32 chars, randomly generated (`openssl rand -hex 16`). **NEVER** `change-me-please-1234567890` (test placeholder).
- [ ] `DASHBOARD_PROOF_SECRET` set (>= 16 chars). **Required** for lab proofs, diplomas and the student proof download — otherwise `503`. See the box in section 5.
- [ ] `JUICESHOP_CTF_SECRET` matches the one in Juice Shop on the student side (if flag verify is on).
- [ ] `DASHBOARD_BIND=127.0.0.1` + reverse proxy if exposing on a public VPS.
- [ ] `DASHBOARD_HTTPS=true` behind a TLS reverse proxy.
- [ ] Firewall opens ONLY the port students must reach.
- [ ] `.env` in `.gitignore` (already done, double-check `git status` after editing).
- [ ] Regular backup of `data/dashboard.sqlite` (Docker volume `juicelab_dashboard_db`) before the lab ends.

---

## 12. DB backup / restore

```bash
# backup (hot, SQLite supports concurrent readers)
docker exec juicelab-dashboard \
  sqlite3 /app/data/dashboard.sqlite ".backup '/tmp/db.backup'"
docker cp juicelab-dashboard:/tmp/db.backup ./dashboard-$(date +%Y%m%d-%H%M).sqlite

# restore
docker cp ./dashboard-20260512-1430.sqlite juicelab-dashboard:/app/data/dashboard.sqlite
docker compose --env-file .env restart dashboard
```

---

## 13. Troubleshooting

### `/login` gives 503 "Dashboard disabled"

`DASHBOARD_TEACHER_TOKEN` not set or < 16 chars in the process env. See § 4 pitfall.

### The token from `docker/.env` does not work

You launched `python3 app.py` directly → that process ignores `docker/.env`. Check via `cat /proc/$PID/environ | tr '\0' '\n' | grep TOKEN`.

### Students see `CORS error`

Add their origin to `DASHBOARD_CORS_ORIGINS` (comma-separated) in `docker/.env`, then :

```bash
docker compose --env-file .env restart dashboard
```

### Students see `403 join not approved`

You enabled the manual approval workflow and have not validated the student. Either approve via `/admin/students`, or disable the workflow (see `docs/COHORT_WORKFLOW.md`).

### Dashboard container crash-loop

```bash
docker compose --env-file .env logs --tail=200 dashboard
```

Common cause: `DASHBOARD_TEACHER_TOKEN` < 16 chars → fail-fast at boot.

### A Windows student: `patch does not apply` during the build

Student-side symptom — the Docker build stops at the `git apply` step with
`error: <file>: patch does not apply` on many files. Cause: Git for Windows
rewrote the patch to CRLF (`core.autocrlf=true`), incompatible with Juice Shop's
LF sources inside the container. The repo now pins LF line endings
(`.gitattributes`). Tell the student to **re-clone cleanly** (an old Windows
clone keeps the CRLF):

```powershell
cd ..
Remove-Item -Recurse -Force juicelab
git clone https://github.com/mo0ogly/juicelab.git
cd juicelab
.\scripts\install-student.ps1 -Dashboard 187.124.39.123 -Cohort M2-IBI-CYBER-2027 -Label PRENOM
```

If it persists: `git config --global core.autocrlf false` then re-clone.
macOS / Linux are never affected. Student detail: `STUDENT-INSTALL-EN.md` § 6.

---

## 14. Going further

- [`docs/DASHBOARD-CENTRAL.md`](./DASHBOARD-CENTRAL.md) — one central dashboard, several client products (JuiceLab + PwnzzAI)
- [`docs/COHORT_WORKFLOW.md`](./COHORT_WORKFLOW.md) — manual approval workflow
- [`docs/CLASSROOM-DEPLOYMENT.md`](./CLASSROOM-DEPLOYMENT.md) — multi-laptop classroom deployment
- [`docs/CTF-INTEGRATION.md`](./CTF-INTEGRATION.md) — CTFd integration (Mode C)
- [`docs/SECURITY_POSTURE.md`](./SECURITY_POSTURE.md) — threat model + mitigations
- [`docs/THREAT_MODEL.md`](./THREAT_MODEL.md) — formal analysis
- [`docs/VPS_HARDENING.md`](./VPS_HARDENING.md) if you deploy on the public internet
