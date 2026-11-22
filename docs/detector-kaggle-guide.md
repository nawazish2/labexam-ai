# Training the detector on Kaggle: a step-by-step guide

For someone who knows web development but not machine learning. You don't write any ML code:
you set up two notebooks, press run, wait, and download two zip files. Kaggle's menu names
change now and then, so a button may be worded a little differently from this page.

## What the two notebooks do, in plain words

- **Notebook 1 (1 to 2 hours)** collects thousands of programs written by people and by AI from
  public datasets, and makes about 3,000 more AI-written ones in a lab style. It cleans them,
  removes duplicates and splits them into training and test sets.
- **Notebook 2 (about 8 hours)** teaches two models (UniXcoder and ModernBERT, three times
  each) to tell human code from AI code, compares them with two simple baselines (TF-IDF and
  MOSS-style winnowing), picks the best one, and tunes it so that at most 5% of honest students
  get flagged, checked on real student code. Then it saves the winner
  as a small file that the app runs on your Mac's CPU.

You get two zip files at the end: the **model** (goes into `detector/model/`) and the
**results** (tables and charts for the report, go into `docs/results/`).

**Total time:** about 30 minutes of setup, then about 10 to 16 hours of waiting. A good plan is
to start notebook 1 in the afternoon, start notebook 2 in the evening, and download in the
morning. You can close the browser and turn off your Mac while they run.

**Cost:** free. Kaggle gives about 30 GPU hours a week; this uses about 8.

## Running it again (the final retrain)

You already have both notebooks on Kaggle from the first run, so you only update them. This
uses about 8 GPU hours, all in notebook 2. Notebook 1 runs without a GPU: it reuses the AI
samples it made last time.

1. **New code.** Download the new `labexam-code.zip` from the project thread. Kaggle > Your
   Work > Datasets > `labexam-code` > **New Version** (top right) > drag the zip in > **Create**.
   Wait until it says the new version is ready.
2. **Notebook 1.** Your Work > `labexam 01 build dataset` > **Edit**.
   - **File > Import Notebook** > pick the new `01_build_dataset.ipynb` > Import (it replaces
     the cells).
   - Right panel, **Accelerator: None**. **Internet: On**.
   - Right panel, **Input**: `labexam-code` should be there. If it shows an update arrow or
     "new version available", click it so it uses the newest version.
   - **Add Input** > Notebooks > Your Work > `labexam 01 build dataset` (this same notebook) >
     **+**. That gives it last time's AI samples.
   - **Save Version > Save & Run All (Commit) > Save**. Close the tab.
3. **Wait about 1 to 1.5 hours**, until notebook 1 shows **Successful**. Its last lines say
   `DATA OK`. If it shows **Error** instead, the data check stopped it before anything was
   wasted: send me the last 50 lines of the log.
4. **Notebook 2.** Your Work > `labexam 02 train eval` > **Edit**.
   - **File > Import Notebook** > pick the new `02_train_eval.ipynb` > Import.
   - Right panel, **Accelerator: GPU T4** (x1 or x2). **Internet: On**.
   - Right panel, **Input**:
     - `labexam-code`: update to the newest version if it offers one.
     - `labexam 01 build dataset`: make sure it uses the **newest version** (the one from step
       3). If it offers an update, click it.
     - `labexam 02 train eval` (its own old output): **remove it** (the three dots or the X next
       to it). It's not needed, and the notebook would ignore its old models anyway.
   - **Save Version > Save & Run All (Commit) > Save**. Close the tab.
5. **Check after 5 minutes** that it's still **Running**. In its first minutes it checks the
   data again and stops with an error if it got the old data, so a quick look saves hours.
6. **Wait about 8 hours**, until it shows **Successful** and the log ends with `ALL DONE`.
7. Download the two zips (step 7 below) and send me `labexam-detector-results.zip`.

The first-time steps are below.

## Step 1: Kaggle account and phone number

1. Sign up at [kaggle.com](https://www.kaggle.com) (signing in with Google is fine).
2. Click your profile picture (top right) > **Settings**.
3. Find **Phone verification** and verify your number. Without it Kaggle won't give you a GPU or
   let notebooks use the internet, and both notebooks need both.
4. On the same Settings page, check that GPU quota shows about 30 hours.

## Step 2: upload the code as a private Kaggle dataset

The repo is private, so Kaggle can't download the code from GitHub by itself. Instead you upload
the code once as a small private dataset, and both notebooks read it from there.

1. Download **`labexam-code.zip`** (about 50 KB). Claude attaches it in the project thread; it
   holds `detector/` and the one backend file the training uses.
2. On Kaggle, left menu > **Datasets** > **+ New Dataset**.
3. Drag `labexam-code.zip` into the upload box. Kaggle may unpack it; that's fine.
4. Title: **`labexam-code`**. Leave it **Private**. Click **Create**.

If the code changes later, make a new zip on your Mac with `sh scripts/kaggle-code-zip.sh` (or
ask Claude), then open the dataset > **New Version**, upload it, and save.

## Step 3: a Hugging Face token (optional)

Most of the datasets and models come from Hugging Face. They're public, so this works without a
token, but a token makes downloads faster and opens any dataset that asks you to accept its terms.

1. Sign up at [huggingface.co](https://huggingface.co).
2. Profile picture > **Settings > Access Tokens > Create new token**.
3. Token type: **Read**. Name: `kaggle`. Click **Create token** and copy it (starts with `hf_`).

## Step 4: get the two notebook files

Download `01_build_dataset.ipynb` and `02_train_eval.ipynb`. Claude attaches them in the project
thread, and they're also in the repo under `detector/` (on your Mac: `git checkout main && git
pull`).

## Step 5: set up and run notebook 1

1. On Kaggle click **Create** (the + button on the left) > **New Notebook**.
2. In the notebook, **File > Import Notebook**, choose the upload/file option, pick
   `01_build_dataset.ipynb` and import it.
3. Click the title at the top left and rename it to `labexam 01 build dataset`.
4. Open the right-hand panel (**Settings** or **Session options**):
   - **Accelerator: GPU T4 x1** or **GPU T4 x2**, whichever is offered (the notebook uses one
     GPU either way). Pick T4, not P100 or TPU.
   - **Internet: On.** If you can't switch it on, the phone isn't verified yet (step 1).
5. **Add the code:** right panel > **Add Input** (or **+ Add data**) > **Datasets** > **Your
   Datasets** > `labexam-code` > click the **+**. It now shows under Input.
6. **Optional, the Hugging Face token:** top menu **Add-ons > Secrets > Add Secret**, label
   `HF_TOKEN`, paste the token, save, and make sure its tick box is on. A secret belongs to one
   notebook, so tick it in each notebook that should use it.
7. **Optional quick check (2 minutes).** Click in the first code cell and press **Shift+Enter**.
   It should print `Code from the dataset input: ...`, then install a few packages with no red
   error. If it doesn't, see [If something fails](#if-something-fails). Then click **Stop
   session** (or the power icon) so it doesn't use GPU time while idle.
8. Top right, click **Save Version**. Choose **Save & Run All (Commit)** and click **Save**.
9. That's it. Kaggle runs the whole notebook on its own servers. You can close the tab.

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
3. Same settings as before: **GPU T4** and **Internet On**. Tick `HF_TOKEN` again if you use it.
4. **Add two inputs** (right panel > **Add Input**):
   - **Datasets** > **Your Datasets** > `labexam-code` (the code, as before).
   - **Notebooks** (or **Your Work**) > `labexam 01 build dataset` (notebook 1's results).
5. **Save Version > Save & Run All (Commit) > Save**, and close the tab.
6. It takes about 8 hours. Kaggle stops a run at 12 hours; if it ever needs a second run,
   the second one picks up where the first stopped (see below).

### How to know notebook 2 is done

Same as notebook 1: **Your Work** > `labexam 02 train detector`, wait for **Successful**. The last
lines of the log say `ALL DONE` and show the export check. The **Output** tab now has:

- `labexam-detector-model.zip`: the trained detector for the app.
- `labexam-detector-results.zip`: the results table, charts and data card for the report.

### If notebook 2 stopped part way

If one model fails, the notebook says `!!! ... FAILED`, carries on with the others, and still
finishes. The end of the log lists any runs that were left out.

If it ran out of time or stopped after some models finished, you don't lose them:

1. Open notebook 2 and click **Edit**.
2. **Add Input** > Notebooks > add `labexam 02 train detector` itself, and pick the version that
   stopped (its Output must show something, for example 1 GB).
3. Keep `labexam-code` and notebook 1 as inputs too.
4. **Save Version > Save & Run All** again. Every model with a finished `runs/<model>/preds.npz`
   is skipped, so only the rest are trained.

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

If you made a GitHub token for the earlier version of these notebooks, delete it now (GitHub >
Settings > Developer settings > Fine-grained tokens). Nothing needs it any more.

## If something fails

Open the notebook's page, click the failed version, and open **Logs**. The red text near the end
says what went wrong. Look it up here, or copy the last 50 lines and paste them to me.

| You see | What it means | Fix |
| --- | --- | --- |
| `No labexam-code input found` and then `HTTP 404` | The notebook can't see the code | Right panel > Add Input > Datasets > Your Datasets > `labexam-code` (step 2 and step 5) |
| `No module named labdetect` | The code input is missing or an old version | Add `labexam-code` as an input, or upload the newest zip as a New Version |
| Internet switch greyed out, or no GPU option | Phone not verified | Step 1 |
| "GPU quota exceeded" | You used the week's 30 hours | Settings shows when it resets; run again then. A stopped notebook 2 resumes (see above) |
| `401`, `403`, `gated` or `accept the conditions` for a dataset or model | Hugging Face wants you to accept its terms | Open that dataset or model's page on huggingface.co while signed in, click agree, run again. Add the `HF_TOKEN` secret (step 3, step 5) and tick it |
| `SchemaError` | A dataset changed its column names | Send me the log; it's a one-line fix in `labdetect/sources.py` |
| `CUDA out of memory` | The GPU ran out of memory | Send me the log; I'll lower the batch size |
| Stopped at 12 hours | Kaggle's time limit | Resume notebook 2 (see above) |
| `export check` says the scores differ | The exported model doesn't match training | Send me the log before using the model |
| Anything else | | Send me the last 50 lines of the log |
