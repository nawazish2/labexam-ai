# Training the detector on Kaggle: a step-by-step guide

For someone who knows web development but not machine learning. You don't write any ML code:
you set up two notebooks, press run, wait, and download two zip files. Kaggle's menu names
change now and then, so a button may be worded a little differently from this page.

## What the two notebooks do, in plain words

- **Notebook 1 (about 2 hours)** collects thousands of programs written by people and by AI from
  public datasets, and makes about 3,000 more AI-written ones in a lab style. It cleans them,
  removes duplicates and splits them into training and test sets.
- **Notebook 2 (about 6 to 9 hours)** teaches three models to tell human code from AI code,
  compares them with two simple baselines (TF-IDF and MOSS-style winnowing), picks the best
  one, and tunes it so that at most 5% of honest students get flagged. Then it saves the winner
  as a small file that the app runs on your Mac's CPU.

You get two zip files at the end: the **model** (goes into `detector/model/`) and the
**results** (tables and charts for the report, go into `docs/results/`).

**Total time:** about 30 minutes of setup, then about 8 to 11 hours of waiting. A good plan is
to start notebook 1 in the afternoon, start notebook 2 in the evening, and download in the
morning. You can close the browser and turn off your Mac while they run.

**Cost:** free. Kaggle gives about 30 GPU hours a week; this uses about 10.

## Step 0: merge PR #57 first

The notebooks download the code from the `main` branch on GitHub. The training code is in PR
#57, so review and merge it before you start. If you don't, notebook 1 fails in its first cell.

## Step 1: Kaggle account and phone number

1. Sign up at [kaggle.com](https://www.kaggle.com) (signing in with Google is fine).
2. Click your profile picture (top right) > **Settings**.
3. Find **Phone verification** and verify your number. Without it Kaggle won't give you a GPU or
   let notebooks use the internet, and both notebooks need both.
4. On the same Settings page, check that GPU quota shows about 30 hours.

## Step 2: a GitHub token (so Kaggle can read the private repo)

The repo is private, so Kaggle needs a key that can only read it.

1. On GitHub open **Settings > Developer settings > Personal access tokens > Fine-grained tokens >
   Generate new token** ([direct link](https://github.com/settings/personal-access-tokens/new)).
2. Name: `kaggle-labexam`. Expiration: 30 days.
3. Repository access: **Only select repositories** > `nawazish2/labexam-ai`.
4. Permissions > Repository permissions > **Contents: Read-only**. Leave everything else as is.
5. Click **Generate token** and copy it (it starts with `github_pat_`). GitHub shows it only once.

## Step 3: a Hugging Face token

Most of the datasets and models come from Hugging Face. A token makes downloads faster and lets
you open datasets that ask you to accept their terms.

1. Sign up at [huggingface.co](https://huggingface.co).
2. Profile picture > **Settings > Access Tokens > Create new token**.
3. Token type: **Read**. Name: `kaggle`. Click **Create token** and copy it (starts with `hf_`).

## Step 4: get the two notebook files

On your Mac, after the merge:

```bash
cd ~/labexam-ai
git checkout main && git pull
ls detector/*.ipynb    # 01_build_dataset.ipynb  02_train_eval.ipynb
```

Or on GitHub open each file under `detector/` and click the **Download raw file** button (the
down-arrow icon above the file).

## Step 5: set up and run notebook 1

1. On Kaggle click **Create** (the + button on the left) > **New Notebook**.
2. In the notebook, **File > Import Notebook**, choose the upload/file option, pick
   `01_build_dataset.ipynb` and import it.
3. Click the title at the top left and rename it to `labexam 01 build dataset`.
4. Open the right-hand panel (**Settings** or **Session options**):
   - **Accelerator: GPU T4 x1** or **GPU T4 x2**, whichever is offered (the notebook uses one
     GPU either way). Pick T4, not P100 or TPU.
   - **Internet: On.** If you can't switch it on, the phone isn't verified yet (step 1).
5. Add the two secrets: **Add-ons > Secrets > Add a new secret** (or **Add Secret**):
   - Label `GITHUB_TOKEN`, value: the GitHub token from step 2.
   - Label `HF_TOKEN`, value: the Hugging Face token from step 3.
   - Make sure **both have their tick box on** for this notebook. A secret that isn't ticked is
     invisible to the notebook.
6. **Optional quick check (2 minutes).** Click in the first code cell and press **Shift+Enter**.
   It should print `GITHUB_TOKEN: found, 93 characters` (or a similar number),
   `Code downloaded: commit ...`, then install a few packages with no red error. If it doesn't,
   see [If something fails](#if-something-fails). Then
   click **Stop session** (or the power icon) so it doesn't use GPU time while idle.
7. Top right, click **Save Version**. Choose **Save & Run All (Commit)** and click **Save**.
8. That's it. Kaggle runs the whole notebook on its own servers. You can close the tab.

### How to know notebook 1 is done

1. On Kaggle, the left menu > **Your Work** (or **Code**) > open `labexam 01 build dataset`.
2. The version shows **Running** while it works, then **Successful** (green tick) or **Error**
   (red). Takes about 1.5 to 2 hours. Kaggle sometimes also sends an email.
3. When it's Successful, open the **Output** tab. You should see a `data` folder with
   `train.parquet`, the test files and `data_card.md`. Open `data_card.md` and check that every
   source has rows. A source with 0 rows means it failed to load; tell me which one.

## Step 6: set up and run notebook 2

1. **Create > New Notebook** again, **File > Import Notebook**, pick `02_train_eval.ipynb`.
2. Rename it to `labexam 02 train detector`.
3. Same settings as before: **GPU T4**, **Internet On**, and tick both secrets
   (`GITHUB_TOKEN`, `HF_TOKEN`). Secrets you added once are offered again; just tick them.
4. Give it notebook 1's results: right panel > **Add Input** (or **+ Add data**). Switch the
   filter to **Notebooks** (or **Your Work**), find `labexam 01 build dataset`, and click the +
   to add it. It now appears under Input.
5. **Save Version > Save & Run All (Commit) > Save**, and close the tab.
6. It takes about 6 to 9 hours. Kaggle stops any run at 12 hours, so this fits.

### How to know notebook 2 is done

Same as notebook 1: **Your Work** > `labexam 02 train detector`, wait for **Successful**. The last
lines of the log say `ALL DONE` and show the export check. The **Output** tab now has:

- `labexam-detector-model.zip`: the trained detector for the app.
- `labexam-detector-results.zip`: the results table, charts and data card for the report.

### If notebook 2 stopped part way

If it ran out of time or hit an error after some models finished, you don't lose them:

1. Open notebook 2 and click **Edit**.
2. **Add Input** > Notebooks > add `labexam 02 train detector` itself (its own last version).
3. **Save Version > Save & Run All** again. It finds the models that already finished and skips
   them.

## Step 7: download the two zip files

1. Open notebook 2's page > **Output** tab.
2. Click `labexam-detector-model.zip` and use its download button. Do the same for
   `labexam-detector-results.zip`.
3. **Don't use "Download All".** The output also holds the training checkpoints, which are many
   gigabytes you don't need.

## Step 8: put them in the project and switch the detector on

On your Mac, with the app running (`docker compose up`):

```bash
cd ~/labexam-ai
unzip ~/Downloads/labexam-detector-model.zip -d detector/model/
unzip ~/Downloads/labexam-detector-results.zip -d docs/results/
ls detector/model        # should list model.onnx, tokenizer.json, detector.json, README.md

docker compose restart worker
docker compose exec worker python -m app.detector check      # loads it and scores two programs
docker compose exec worker python -m app.detector backfill   # scores answers handed in earlier
```

If `check` prints two scores and no error, the detector is on. From now on every answer that's
handed in gets a score, and the teacher sees it on the desk, the results table and each
student's page. It's only a hint and never changes marks.

Git ignores the model files, so only `docs/results/` goes into a pull request. Tell me when the
files are there and I'll open that PR and write the results into the report (#29). The main
table is `docs/results/results.md`.

Last, delete the GitHub token (GitHub > Settings > Developer settings > Fine-grained tokens >
`kaggle-labexam` > Delete). Kaggle doesn't need it any more.

## If something fails

Open the notebook's page, click the failed version, and open **Logs**. The red text near the end
says what went wrong. Look it up here, or copy the last 50 lines and paste them to me.

| You see | What it means | Fix |
| --- | --- | --- |
| `GITHUB_TOKEN: not available` at the top of the log | The notebook can't see the secret | In the notebook's editor, Add-ons > Secrets: check `GITHUB_TOKEN` is spelled exactly like that and its tick box is on, then Save Version again |
| `HTTP 401` | GitHub says the token is wrong or expired | Make a new token (step 2) and paste it into the secret again (Add-ons > Secrets > edit) |
| `HTTP 404` with a token found | The token can't see the repo | Make a new token with Repository access > Only select repositories > `labexam-ai` |
| `HTTP 403` | The token has no read permission | Make a new token with Contents: Read-only |
| `Couldn't reach GitHub` | No internet in the notebook | Settings > Internet On (needs the phone number) |
| `No such file` for `requirements.txt` or `No module named labdetect` | The training code isn't on `main` yet | Merge PR #57 (step 0), then run again |
| Internet switch greyed out, or no GPU option | Phone not verified | Step 1 |
| "GPU quota exceeded" | You used the week's 30 hours | Settings shows when it resets; run again then. A stopped notebook 2 resumes (see above) |
| `401`, `403`, `gated` or `accept the conditions` for a dataset or model | Hugging Face wants you to accept its terms | Open that dataset or model's page on huggingface.co while signed in, click agree, run again. Check `HF_TOKEN` is ticked |
| `SchemaError` | A dataset changed its column names | Send me the log; it's a one-line fix in `labdetect/sources.py` |
| `CUDA out of memory` | The GPU ran out of memory | Send me the log; I'll lower the batch size |
| Stopped at 12 hours | Kaggle's time limit | Resume notebook 2 (see above) |
| `export check` says the scores differ | The exported model doesn't match training | Send me the log before using the model |
| Anything else | | Send me the last 50 lines of the log |
