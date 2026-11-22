# LabExam AI online

LabExam AI runs on one free cloud server, so any laptop or phone can open it at a normal https
link and nobody's own laptop has to stay on. The server is an **Oracle Cloud Always Free** ARM
machine (4 cores, 24 GB of memory), and it runs the same containers as a laptop does:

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

## 1. Make the server (once, in the browser)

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

## 2. Put LabExam AI on it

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

## 3. Testing it many times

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

## Everyday commands (on the server, in `~/labexam-ai`)

| Task | Command |
| --- | --- |
| Update to the newest `main` | `git pull && docker compose up -d --build` |
| Is everything up? | `docker compose ps` |
| Logs | `docker compose logs -f api worker web` |
| Restart everything | `docker compose restart` |
| Copy the database backups to the Mac (run on the Mac) | `scp -r -i ~/.ssh/labexam-oracle.key ubuntu@<public IP>:labexam-ai/backups ./backups-online` |

The containers start again by themselves after the server reboots. The database is still
copied to `backups/` every 5 minutes, and README.md "Backups" says how to bring one back.

## If something goes wrong

- **The link doesn't open at all**: check the three ingress rules in step 1.3, and
  `sudo iptables -L INPUT -n | head` on the server shows ACCEPT lines for 80 and 443.
- **Certificate error**: Caddy couldn't reach Let's Encrypt over port 80, usually the same
  firewall rules. `docker compose logs web` says why; it tries again by itself.
- **Viva questions are the fallbacks**: Qwen isn't downloaded yet
  (`docker compose exec ollama ollama list`), or was too slow; the viva never waits forever.
- **Out of memory**: `free -h`. Qwen takes about 5 GB and Whisper "small" about 1 GB; 24 GB is
  plenty for a class of 30.
