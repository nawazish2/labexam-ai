# Team trial setup (11 Nov)

Nawazish's MacBook is the server; the other laptops only need a browser. Do the setup the day before, then the fallback drills, so nothing is new on the day.

## 1. The server laptop

1. Plug the MacBook in, and set it not to sleep while plugged in (System Settings → Battery → Options → "Prevent automatic sleeping on power adapter when the display is off").
2. In `.env`, set `JWT_SECRET` to the output of `openssl rand -hex 32`. Changing it later signs everyone out.
3. Start Ollama (`ollama serve`, or the menu bar app) and check the model is pulled: `ollama list` shows `qwen2.5-coder:7b`.
4. Start everything, with nginx for the Wi-Fi:

   ```sh
   docker compose -f docker-compose.yml --profile lan up -d --build --wait
   ```

   `-f docker-compose.yml` leaves out the dev setup (live reload and the Vite server), which the trial doesn't need.
5. Fetch the Whisper model once, so the first spoken answer doesn't wait for a download: `docker compose exec api python -m app.speech download`.
6. Remove the demo accounts: `docker compose exec api python -m app.users remove teacher@example.com`, then `... remove 9990001`. Add the real teacher with `python -m app.users add-teacher`, and the students by CSV (`POST /api/students/import`, or the Students page once it exists). Print each student's password on a slip.
7. Check it: `docker compose exec api python -m app.exam_check` runs a whole exam end to end and cleans up after itself.

## 2. The lab's laptops

1. Put every laptop on the same Wi-Fi as the server. Phone hotspots and college Wi-Fi with "client isolation" block laptops from reaching each other; if the address below doesn't open, use a hotspot from a phone or a cheap router.
2. Find the server's address on the Mac: `ipconfig getifaddr en0` (for example `192.168.1.23`). On Windows it is the IPv4 address in `ipconfig`.
3. On each laptop, open `http://192.168.1.23/`. If macOS asks whether Docker (or OrbStack) may accept incoming connections, allow it. If port 80 is taken, set `LAN_PORT=8080` in `.env`, start again, and open `http://192.168.1.23:8080/`.
4. Use a different browser or a private window for each extra student on the same laptop; a sign-in is per browser.

Only nginx is reachable from the Wi-Fi. The database, the sandbox and the API's own port answer on the server laptop alone.

## 3. Fallback drills (#26)

Run each once during a practice exam with one student, then put the service back. Each row says what should happen; if it doesn't, it is a bug to fix before the trial.

| Switch off | How | What should happen | Put it back |
| --- | --- | --- | --- |
| A student's browser | Close the tab mid-exam, open the address again and sign in | The question and the last autosaved code are back; the clock shows the same time left | |
| A student's Wi-Fi | Turn Wi-Fi off for a minute while typing | Typing carries on; the code saves when the Wi-Fi is back. Past the deadline, the server hands in the last saved code | Wi-Fi on |
| The sandbox | `docker compose stop sandbox`, then hand in | The answer shows "grading" and waits; nothing is lost | `docker compose start sandbox`: the answer is graded within seconds |
| Ollama | Quit Ollama, then hand in | After about a minute the viva starts with the teacher's fallback questions plus a predict-the-output question | Start Ollama |
| Whisper | Answer by voice with the microphone muted | The answer box asks the student to type instead | |
| The worker | `docker compose stop worker` during an exam, past a student's deadline | Answers wait as "grading" while it is down; nothing is lost | `docker compose start worker`: unfinished jobs are picked up, overdue students handed in |
| The whole server | `docker compose restart` mid-exam | Every student is back where they were after a refresh | (restarts by itself) |
| JPlag | `docker compose stop worker` before the exam ends | The Copy check tab says it runs when the exam is over; marks are unaffected | `docker compose start worker`: the check runs within seconds, or press Run again |

The detector drill comes with the detector (#19).

**Spoken viva answers need https.** Browsers only open the microphone on a secure page (https, or `localhost`). Over plain `http://192.168.1.23/` the viva page doesn't offer recording and students type their answers, which is a supported way to answer. To test spoken answers on a student laptop, serve the app over https, or in Chrome on that laptop open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`, add `http://192.168.1.23` and relaunch.

## 4. After the trial

- Copy the results out before anything else: `docker compose exec db pg_dump -U labexam labexam > trial-11-nov.sql`.
- Recordings are deleted once transcribed, and any left behind (a crash mid-upload) are cleared within ten minutes by the worker. Only transcripts are kept.
- Stop with `docker compose -f docker-compose.yml --profile lan down` (without `-v`, which would delete the database).
