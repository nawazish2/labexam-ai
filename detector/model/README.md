Copy the detector's `model.onnx`, `tokenizer.json` and `detector.json` here (see
[../README.md](../README.md#handing-the-model-to-the-app)). Git ignores everything in this
folder except this file. Docker mounts it into the API and the worker at `/detector`.
