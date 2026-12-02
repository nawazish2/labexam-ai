# LabExam AI online

There are two ways to put LabExam AI online. Both run exactly the same containers as a laptop
does; only the way in from the internet differs.

| | Free: from the Mac | A free cloud server |
| --- | --- | --- |
| Costs | nothing, no account, no card | nothing, but needs an Oracle Always Free machine (often out of capacity) |
| Runs on | the Mac, which must stay on and awake | the server; the Mac can be off |
| Link | `https://<random words>.trycloudflare.com`, new each time the tunnel starts | a fixed `https://labexam.<ip>.sslip.io` |
| Qwen | the Ollama app on the Mac's GPU (fast) | the server's CPU (30 to 60 s a viva question) |

## Free: from the Mac (Cloudflare quick tunnel)

```
 any laptop or phone ──https──▶ Cloudflare ══tunnel══▶ Mac: Caddy (web app + /api) ──▶ API ──▶ PostgreSQL
                                                                                       │
                                                          worker ──────────────────────┼──▶ go-judge sandbox
                                                                                       └──▶ Ollama app (Qwen2.5-Coder 7B)
                                                          (Whisper and the detector run inside the worker and the API)
```

- **Cloudflare's quick tunnel** (`cloudflared`, free, no account) connects *out* from the Mac to
  Cloudflare and gets a public https link. Visitors reach Cloudflare, which sends their requests
  down the tunnel. No port on the Mac or the router is opened, and https comes from Cloudflare,
  so the viva page can use the microphone on any laptop or phone.
- **Caddy** serves the built web app and forwards `/api` (and the WebSockets) to the API: the
  same Caddy as on a cloud server, with [`Caddyfile.tunnel`](../frontend/caddy/Caddyfile.tunnel).
- **Everything else is the normal stack**: PostgreSQL, the go-judge sandbox, the API and the
  worker from `docker-compose.yml`, plus Qwen in the Ollama app on the Mac.

The files: [`deploy/compose.tunnel.yml`](../deploy/compose.tunnel.yml) (Caddy and the tunnel,
merged over `docker-compose.yml`) and [`deploy/tunnel.sh`](../deploy/tunnel.sh).

### Step by step, on the Mac

**1. Update the code.**

```bash
cd ~/labexam-ai
git checkout main && git pull
```

**2. A secret login key.** The site is public, so it must not use the development key
(`tunnel.sh` refuses to start without one). Skip this if `.env` already has a `JWT_SECRET=` with
a value (`grep JWT_SECRET .env`).

```bash
sed -i '' "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" .env
```

Changing it signs everyone out once; passwords stay the same.

**3. The AI models.**

- **Qwen2.5-Coder 7B** (variants and viva questions): open the **Ollama** app, then
  `ollama pull qwen2.5-coder:7b` (once, about 5 GB). Check: `ollama list`.
- **Whisper** (spoken viva answers): nothing to do. The worker downloads the "small" model into
  the `data` volume the first time someone answers aloud, and keeps it.
- **The AI-code detector** (UniXcoder, ONNX): the files must be in `detector/model/` (they aren't
  in git). Check with `ls detector/model/`; `tunnel.sh` prints whether it loads.

**4. Start it.** The first build takes a few minutes.

```bash
sh deploy/tunnel.sh
```

It builds the web app (Bun) and the backend, starts the database, sandbox, API, worker, Caddy
and the tunnel, waits for the link, checks it answers, checks the detector, and ends with:

```
== LabExam AI is online at https://<random words>.trycloudflare.com
```

Open that link on another laptop or a phone, on mobile data, to be sure it works from outside.

**5. Keep the Mac awake** while the site should be up: plugged in, lid open, and in a second
Terminal window `caffeinate -dis` (stop it with Ctrl+C).

**6. Accounts.** The site uses the Mac's own database, so every exam, student and mark already
there is online too. The demo accounts' password `labexam-demo` is public, so before sending the
link to anyone but an examiner, give the teacher a new password:

```bash
docker compose exec api python -m app.users set-password teacher@example.com
```

**7. Test it through the link** (each says plainly whether it passed):

```bash
docker compose exec -T -e API_URL=https://<link> api python -m app.exam_check   # one whole exam
sh scripts/test-round.sh https://<link>                                       # the full test round
```

### Everyday commands (on the Mac, in `~/labexam-ai`)

| Task | Command |
| --- | --- |
| Start, or start again after a restart (prints the new link) | `sh deploy/tunnel.sh` |
| Show the link again | `sh deploy/tunnel.sh link` |
| Take the site offline (data stays) | `sh deploy/tunnel.sh stop` |
| Logs | `sh deploy/tunnel.sh logs` |
| Back to day-to-day development (Vite on localhost:5173) | `sh deploy/tunnel.sh stop && docker compose up -d` |

`http://localhost:8000/docs` still works on the Mac while the site is online. The link changes
whenever the tunnel starts again (a Mac restart, `tunnel.sh stop`), so send the new one round.
Cloudflare's quick tunnels are meant for testing and demos and carry no uptime promise, which
suits a project demo; a fixed link would need a domain of your own on Cloudflare.

**If something goes wrong:** no link after 2 minutes means the Mac can't reach Cloudflare
(`sh deploy/tunnel.sh logs`; try another network, some college Wi-Fi blocks it). Viva
questions that are always the fallbacks mean Ollama isn't running or the model isn't pulled.

## Or: a free cloud server (Oracle Always Free)

The server is an **Oracle Cloud Always Free** ARM machine (4 cores, 24 GB of memory), and it
runs the same containers as a laptop does, so nobody's own laptop has to stay on:

```
 any laptop ──https──▶ Caddy (web app + /api) ──▶ API ──▶ PostgreSQL
                                                   │
                                     worker ───────┼──▶ go-judge sandbox
                                                   └──▶ Ollama (Qwen2.5-Coder 7B), Whisper, detector
```

- **Caddy** serves the built web app and forwards `/api` (and the WebSockets) to the API. It
  gets a real certificate from Let's Encrypt by itself, so the viva page can use the
  microphone and no laptop has to install anything.
- **The address** is free: `labexam.<the server's IP with dashes>.sslip.io` (sslip.io answers
  any name with the IP inside it). If you own a domain, point an `A` record at the server
  (Cloudflare's free DNS works, with the proxy switched off, "DNS only") and set `SITE_ADDRESS`.
- **Qwen runs on the server's CPU**, so it is slower than on a Mac: about 30 to 60 seconds for a
  viva question. Variants are made before the exam, so they're not in a hurry.
- Only ports 80 and 443 are open. The database, the sandbox, the API's own port and Ollama are
  reachable only from inside the server.

The files: [`deploy/compose.cloud.yml`](../deploy/compose.cloud.yml) (Ollama and Caddy, merged
over `docker-compose.yml`), [`frontend/caddy/Caddyfile`](../frontend/caddy/Caddyfile),
[`deploy/setup.sh`](../deploy/setup.sh) and [`deploy/check.sh`](../deploy/check.sh).

### 1. Make the server (once, in the browser)

1. Sign up at [cloud.oracle.com](https://cloud.oracle.com). Pick **India South (Hyderabad)** or
   **India West (Mumbai)** as the home region; it can't be changed later. The card is only
   verified, not charged.
2. **Compute → Instances → Create instance**:
   - Image: **Canonical Ubuntu 24.04**.
   - Shape: **Ampere → VM.Standard.A1.Flex**, **4 OCPUs, 24 GB** memory.
   - Networking: a new virtual cloud network with a public subnet, "Assign a public IPv4 address".
   - SSH keys: **Save private key** (for example as `~/.ssh/labexam-oracle.key` on the Mac).
   - Boot volume: 100 GB.
   - "Out of capacity" is common for free ARM machines: try another availability domain, or
     again later. Or let [`deploy/oracle-retry.sh`](../deploy/oracle-retry.sh) keep asking from
     the Mac until one is free (it needs the OCI CLI: `brew install oci-cli`, and an API key from
     Profile → API keys → Add API key). It makes the network, opens ports 80 and 443, and prints
     the public IP, so steps 3 and 4 are done too.
3. Open the instance's **subnet → Security list → Add ingress rules**, source `0.0.0.0/0`:
   TCP port 80, TCP port 443 and UDP port 443.
4. Note the instance's **public IP address**.

Oracle can reclaim a free machine that sits nearly idle for 7 days. Upgrading the account to
**Pay As You Go** stops that; it stays free within the Always Free limits.

### 2. Put LabExam AI on it

From the Mac:

```bash
chmod 600 ~/.ssh/labexam-oracle.key
ssh -i ~/.ssh/labexam-oracle.key ubuntu@<public IP>
```

On the server, give it read-only access to the private repo with a deploy key:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub
```

Add that line on GitHub under **the repo → Settings → Deploy keys → Add deploy key** (leave
"Allow write access" off). Then:

```bash
git clone git@github.com:nawazish2/labexam-ai.git
cd labexam-ai
sh deploy/setup.sh
```

`setup.sh` installs Docker, opens ports 80 and 443 in the server's own firewall (Oracle's
Ubuntu blocks them), makes `.env` with new secrets (`JWT_SECRET`, the database password) and the
site's name, builds and starts everything, and downloads Qwen. The first run takes 15 to 30
minutes. At the end it prints the link.

Make the teacher account. **Never run `python -m app.users demo` online**: its password is
public, so anyone could sign in as the teacher.

```bash
docker compose exec api python -m app.users add-teacher --name "Nawazish Khan" --email <your email>
```

Students are added on the Students page, as on a laptop.

### The AI-code detector

The model isn't in git. From the Mac, copy it across, then load it:

```bash
scp -i ~/.ssh/labexam-oracle.key detector/model/* ubuntu@<public IP>:labexam-ai/detector/model/
ssh -i ~/.ssh/labexam-oracle.key ubuntu@<public IP>
cd labexam-ai
docker compose restart api worker
docker compose exec api python -m app.detector check
```

### 3. Testing it many times

Run these after every update, and as often as you like before the demo. Each one says plainly
whether it passed.

| What | Where | Command |
| --- | --- | --- |
| Whole exams through the live https link: hand in, grading, spoken viva answer, copy check, sign-off (cleans up after itself) | server | `sh deploy/check.sh 5` (5 exams in a row) |
| The same exam in a real browser, from another laptop over the internet | Mac, in `frontend/` | see below |
| 30 students handing in at once, through Caddy | server | see below |
| By hand: 2 or 3 laptops and a phone, one exam, the mic answer on each | anywhere | the [trial checklist](trial-setup.md) |

**Browser test from the Mac.** Make a test teacher and student on the server first
(`add-teacher --email test.teacher@example.com`, `add-student --roll-no 9990002 ...`, with one
password for both), then on the Mac:

```bash
cd frontend
BASE_URL=https://<site> E2E_TEACHER=test.teacher@example.com E2E_STUDENT=9990002 \
  E2E_PASSWORD=<that password> bun run e2e
```

**Load test through Caddy**, on the server:

```bash
docker compose exec api python -m app.seed load            # prints a password
LOADTEST_HOST=https://<site> LOADTEST_PASSWORD=<printed password> \
  docker compose --profile loadtest run --rm loadtest
```

The report lands in `docs/results/loadtest.html` on the server; copy it to the Mac with `scp`.
Afterwards, `docker compose exec api python -m app.seed remove` deletes the 30 test students.

### Everyday commands (on the server, in `~/labexam-ai`)

| Task | Command |
| --- | --- |
| Update to the newest `main` | `git pull && docker compose up -d --build` |
| Is everything up? | `docker compose ps` |
| Logs | `docker compose logs -f api worker web` |
| Restart everything | `docker compose restart` |
| Copy the database backups to the Mac (run on the Mac) | `scp -r -i ~/.ssh/labexam-oracle.key ubuntu@<public IP>:labexam-ai/backups ./backups-online` |

The containers start again by themselves after the server reboots. The database is still
copied to `backups/` every 5 minutes, and README.md "Backups" says how to bring one back.

### If something goes wrong

- **The link doesn't open at all**: check the three ingress rules in step 1.3, and
  `sudo iptables -L INPUT -n | head` on the server shows ACCEPT lines for 80 and 443.
- **Certificate error**: Caddy couldn't reach Let's Encrypt over port 80, usually the same
  firewall rules. `docker compose logs web` says why; it tries again by itself.
- **Viva questions are the fallbacks**: Qwen isn't downloaded yet
  (`docker compose exec ollama ollama list`), or was too slow; the viva never waits forever.
- **Out of memory**: `free -h`. Qwen takes about 5 GB and Whisper "small" about 1 GB; 24 GB is
  plenty for a class of 30.
