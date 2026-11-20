#!/bin/sh
# Makes labexam-code.zip, the code the Kaggle notebooks read (docs/detector-kaggle-guide.md, step 2):
# detector/ and the one backend file training uses, from the last commit.
set -e
cd "$(dirname "$0")/.."
git archive --format=zip --prefix=labexam-ai/ -o labexam-code.zip HEAD detector backend/app/codetext.py
echo "Wrote labexam-code.zip. Upload it as the private Kaggle dataset labexam-code (or a New Version of it)."
