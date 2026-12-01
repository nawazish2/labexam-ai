# Team trial setup (11 Nov)

Nawazish's MacBook is the server; the other laptops only need a browser. Do the setup the day before, then the fallback drills, so nothing is new on the day.

## 1. The server laptop

1. Plug the MacBook in, and set it not to sleep while plugged in (System Settings → Battery → Options → "Prevent automatic sleeping on power adapter when the display is off").
2. In `.env`, set `JWT_SECRET` to the output of `openssl rand -hex 32`. Changing it later signs everyone out. nginx won't start for the lab's Wi-Fi without it.
3. Start Ollama (`ollama serve`, or the menu bar app) and check the model is pulled: `ollama list` shows `qwen2.5-coder:7b`.
4. Find the Mac's Wi-Fi address on the trial network (`ipconfig getifaddr en0`, for example `192.168.1.23`) and its local name (System Settings → General → Sharing, shown under "Local hostname", for example `nawazish-mac.local`). Put both in `.env`, so the https certificate names them: `LAN_HOSTS=192.168.1.23,nawazish-mac.local`. If the address changes on another network, change it here and start nginx again; the certificate is remade by itself.
5. Start everything, with nginx for the Wi-Fi:

   ```sh
   docker compose -f docker-compose.yml --profile lan up -d --build --wait
   ```

   `-f docker-compose.yml` leaves out the dev setup (live reload and the Vite server), which the trial doesn't need.
6. Fetch the Whisper model once, so the first spoken answer doesn't wait for a download: `docker compose exec api python -m app.speech download`.
7. Remove the demo accounts: `docker compose exec api python -m app.users remove teacher@example.com`, then `... remove 9990001`. Add the real teacher with `python -m app.users add-teacher`, and the students on the Students page: import a CSV of 15 trial students (roll numbers TR01 to TR15), then print the one-time passwords it shows, one slip per student.
8. Check it: `docker compose exec api python -m app.exam_check` runs a whole exam end to end and cleans up after itself.

## 2. The lab's laptops

1. Put every laptop on the same Wi-Fi as the server. Phone hotspots and college Wi-Fi with "client isolation" block laptops from reaching each other; if the address below doesn't open, use a hotspot from a phone or a cheap router.
2. On each laptop, open `https://192.168.1.23/` (the address from step 4 above; typing `http://` also works, it sends you on to https). If macOS asks whether Docker (or OrbStack) may accept incoming connections, allow it.
3. Make the laptop trust the server once, so there is no warning and the microphone works (see below).
4. Use a different browser or a private window for each extra student on the same laptop; a sign-in is per browser.

If port 80 or 443 is taken on the Mac, set `LAN_PORT=8080` and `LAN_HTTPS_PORT=8443` in `.env`, start again, and open `https://192.168.1.23:8443/`.

### Trusting the server (once per laptop)

The app is served over https because browsers only open the microphone for spoken viva answers on a secure page. The certificate comes from a small certificate authority that nginx made on the Mac the first time it started. A laptop that has never seen it shows a "Your connection is not private" warning.

Install the authority once on each student laptop. Open `http://192.168.1.23/labexam-ca.crt` to download `labexam-ca.crt`, then:

- **Windows (Chrome, Edge):** open the file, choose Install Certificate → Current User → "Place all certificates in the following store" → Browse → Trusted Root Certification Authorities → Finish, and answer Yes. Restart the browser.
- **macOS (Chrome, Safari):** open the file, which adds it to Keychain Access. Double-click "LabExam AI local CA", open Trust, set "When using this certificate" to Always Trust, and close the window (it asks for the laptop's password).
- **Firefox (any system):** Settings → Privacy & Security → Certificates → View Certificates → Authorities → Import, pick the file, and tick "Trust this CA to identify websites".

Reload `https://192.168.1.23/`: the padlock shows with no warning. The authority stays the same when nginx is rebuilt or the address changes, so this is done once. It can only vouch for private addresses (`10.x`, `172.16–31.x`, `192.168.x`) and names ending in `.local`, never a real website, so it is safe to install on a teammate's laptop, but remove it after the trial (see section 4).

**No time to install it?** On the warning page, choose Advanced → "Proceed to 192.168.1.23 (unsafe)". The page is still encrypted and the microphone still works; the browser shows "Not secure" in the address bar and may ask again after it restarts.

Only nginx is reachable from the Wi-Fi. The database, the sandbox and the API's own port answer on the server laptop alone.

## 3. Fallback drills (#26)

Do these after the setup above, with the server running. Each one switches something off in the middle of a practice exam; if it doesn't behave as described, it is a bug to fix before the trial.

### On the server: one command

```sh
docker compose --profile drills run --rm drills
```

It takes about four minutes (plus quitting and starting Ollama) and prints one line per check. It makes its own throwaway teacher, students and exams, deletes them at the end, and puts back every service it stopped. To run only some: `... run --rm drills sandbox worker`.

| Drill | What it switches off | What must happen |
| --- | --- | --- |
| `restart` | Restarts every container mid-exam | The student is still signed in, with the same code and the same time left, and can hand in |
| `sandbox` | Stops the sandbox for a minute, then a student hands in | The answer waits as "queued", then is graded once the sandbox is back. A practice run made meanwhile finishes too |
| `worker` | Stops the worker, then the teacher ends the exam | Nothing happens while it is down; once it is back, the late student's saved code is handed in and graded, and the copy check runs. Marks don't change |
| `ollama` | Asks you to quit Ollama, then a student hands in | The viva starts within a minute with the teacher's fallback questions plus a predict-the-output question, which the sandbox scores. Then it asks you to start Ollama again |

The `ollama` drill also sends a recording with no words in it: the transcript comes back empty or failed, and the student types instead.

### At a student laptop

These need a person and a browser. Run them once in a practice exam.

| Switch off | How | What should happen |
| --- | --- | --- |
| The browser tab | Close the tab mid-exam, open the address again | The question and the code are back; the clock shows the same time left |
| The Wi-Fi | Turn Wi-Fi off for a minute while typing | The bottom bar says "Reconnecting... keep typing, it saves locally" and the top bar "Not saved to the server · kept on this laptop". Once the Wi-Fi is back, the code saves within ten seconds. Refreshing the page straight after the Wi-Fi comes back keeps the unsaved typing |
| The microphone | Block the microphone for the page (the icon left of the address), start the viva and press the microphone button | A red line says the microphone is blocked; "Type instead" opens a box, and typed answers are scored the same way |
| https trust | Open the app on a laptop that hasn't installed `labexam-ca.crt`, or in a fresh private window | The warning page; Advanced → Proceed opens the app, and a spoken answer still records |

The detector drill comes with the detector (#19): with no model files, `/api/health` says `"detector": "off"` and no hint shows, which the drills above already run through.

**Spoken viva answers need https**, which nginx serves (section 2). If a browser still refuses the microphone (it was denied once, or the laptop has none), the viva page offers typing, which is a supported way to answer. To allow it again in Chrome, click the icon left of the address and turn Microphone on.

## 4. Trial day (#27)

The scripted version of this day, which can be repeated on this laptop or the deployed site, is a test round: [test-rounds.md](test-rounds.md).

About 15 sessions: 5 honest, 5 planted (an AI-written answer, #25) and 5 copies, as on the scenario sheet (#18). Nawazish runs all of them back to back, acting as the students on 2 or 3 laptops (extra browsers or incognito windows also count as sessions). Nobody looks at the flags until the export at the end.

**Before the first session**
- Sections 1 and 2 are done, and the drills in section 3 pass on this network.
- Each trial problem is on the Problems page with its versions approved (at least 5, so neighbours differ), and has its 3 fallback viva questions (#15).
- The scenario sheet is ready as a CSV with the columns `roll_no` and `scenario` (honest, planted or copy). Add an `exam` column with the exam's number if a roll number sits more than one exam.
- Start a screen recording on the server laptop. It doubles as material for the backup video (#28).

**Each round (one exam, 4 or 5 students)**
1. On Exams, make the exam, seat the round's students and start it.
2. Each student signs in on a laptop with their slip and codes as their scenario says.
   - **Honest:** writes their own answer.
   - **Planted:** types in the AI-written answer for their version, then takes the viva honestly, as someone who didn't write it.
   - **Copy:** sits next to their source and copies the answer with small changes (names, spacing, order).
3. Everyone hands in and takes the viva. Speak at least one answer per student, so voice is in the results.
4. On Results, check every score. Fix any score the model got wrong (the reason is logged), then sign off. The copy check runs by itself once the exam is over.

**Load test (once, after the rounds):** `docker compose exec api python -m app.seed load` prints a password; then run `LOADTEST_PASSWORD=<password> docker compose --profile loadtest run --rm loadtest` for 30 virtual students, and finally `docker compose exec api python -m app.seed remove`. The results go to `docs/results/`.

## 5. After the trial

- Copy the results out before anything else: `docker compose exec db pg_dump -U labexam labexam > trial-11-nov.sql`.
- Export the trial's results for the report (#29):

  ```sh
  docker compose cp scenarios.csv api:/data/scenarios.csv
  docker compose exec api python -m app.trial export --scenarios /data/scenarios.csv
  docker compose cp api:/data/trial ./trial-results
  ```

  This writes three files to `trial-results/`. `sessions.csv` has one row per session: marks, each viva answer's score and how it was given, the detector's score, the closest copy match and the hints. `pairs.csv` lists every pair of answers the copy check matched. `summary.csv` counts, by scenario, the sessions with a low viva (under half the viva marks), an AI flag and a copy flag (50 % or more). To export only some exams, put their numbers after `export`.
- Recordings are deleted once transcribed, and any left behind (a crash mid-upload) are cleared within ten minutes by the worker. Only transcripts are kept.
- Stop with `docker compose -f docker-compose.yml --profile lan down` (without `-v`, which would delete the database).
- Remove "LabExam AI local CA" from each student laptop: on Windows run `certmgr.msc` and delete it under Trusted Root Certification Authorities → Certificates; on macOS delete it in Keychain Access; in Firefox delete it under View Certificates → Authorities. To make a new authority on the Mac (every laptop must then install the new one), run `docker volume rm labexam_certs` while nginx is stopped.
