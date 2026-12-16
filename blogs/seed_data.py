"""Initial accounts and the two launch articles (used by the data migration)."""

from datetime import datetime, timezone

DEMO_USERS = [
    {
        # Superuser for /admin/. The account signs in as "mina"; its display name
        # on the public pages is "Lin", the pen name the blog is written under.
        "username": "mina",
        "email": "mina@example.com",
        "password": "MinaBlog!2026",
        "first_name": "Lin",
        "is_staff": True,
        "is_superuser": True,
    },
    {
        # Second ordinary account, used to demonstrate the owner check (403).
        "username": "kai",
        "email": "kai@example.com",
        "password": "KaiBlog!2026",
        "first_name": "",
        "is_staff": False,
        "is_superuser": False,
    },
]

FACE_SCORE_TEXT = """Topic: Project note · 01 · face-score-app
[[hero:face]]

A face-scoring app has one claim it can check: how far its number lands from a human label. I built face-score-app as a Windows desktop tool that runs on the CPU and keeps every photo on the machine. The result I trust most is not the demo. It is the size of the gap between the target and what the model reached.

## The target was 80% and the deployed result was 68.09%

The main test set is SCUT-FBP5500 fold1: 1,100 held-out faces, with labels mapped from a 1–5 scale to 1–10 by multiplying by two. A prediction counts as close enough when it lands within ±0.5 of the label, called hit@0.5, with horizontal-flip test-time augmentation switched on.

The deployed male-plus-female combination reached **68.09% hit@0.5**, with **mean absolute error 0.42** and Pearson **0.914**. That leaves the original 80% target 11.91 points away. The gap is the first result in the README for a reason.

[[exhibit:routes]]

The split by route adds detail. Generic SCUT weights reach 67.18% on all 1,100 faces. Male-only weights reach 71.81% on the 525 male faces. Female-only weights reach 64.70% on the 575 female faces. The female route did not beat the generic model on its own subset, so the app defaults to generic and keeps the male and female weights as an explicit choice.

## Four gates run before a score appears

A regression head will return a number for almost any crop. The app makes that number harder to produce by checking the input first. Four stages sit between a photo and the score shown in the window.

- **Detect and gate.** MediaPipe finds the largest face and 468 landmarks. Yaw, pitch, face size, blur and smoothing are checked. A side angle, a small face or a soft photo is refused or marked down in confidence.
- **Measure geometry.** Fourteen numbers come from the landmarks: face ratios, symmetry, eye fissure width, nose width, mouth width and brow-to-eye distance, among others.
- **Fuse crop and numbers.** A ResNet18 reads the aligned 224×224 crop. A small MLP encodes the 14 geometric features, and a fusion head predicts the score.
- **Calibrate the output.** Horizontal-flip TTA and the quality gates adjust score and confidence. The window shows raw score, calibrated score and confidence beside the photo.

[[exhibit:gates]]

The packaged Windows onedir build is **1.25 GB** on disk, and the release zip is about **603 MiB**, because PyTorch, MediaPipe and the weights travel with the app. In exchange, inference needs no account, no server and no upload. The README states that user photos are never sent off the machine.

## Where it breaks is the second result

Cross-domain evaluation is less kind. On MEBeauty the hit@0.5 rate is **31.62%**. On a crowd-labelled test set it sits near **27%**. Those numbers are not only a model problem. When the crowd set's own annotations are split into two random halves, the two halves agree within ±0.5 only **33.4%** of the time. A test set cannot measure a model more sharply than its own labels allow.

[[exhibit:domains]]

The shipped weights also differ in usefulness. MEBeauty weights remain in the bundle but are marked not recommended in the app: scores cluster between 1 and 5 and occasionally pin at 1.00. The generic SCUT route stays the default.

I read this as a ranking of evidence about a model. It says nothing about the worth of a person. A model trained on one population and one labelling scale does not transfer cleanly to another. The README puts the same limit in plain terms: the app is for study and play. It should stay out of decisions about people in hiring, dating, credit or health. Scores belong next to the confidence value and the domain they came from.

> A score only means something when you can say how far off it is.

## What I would fix next

Three changes would teach me more than another point of accuracy:

- **Publish the label ceiling next to every score.** Hit rate, MAE and the annotation agreement of the test set belong in the same table. The third number gives 68.09% and 31.62% their proper context: both depend on how well the test labels agree with themselves.
- **Check calibration as well as error.** A confidence number is useful when cases with low confidence are also the cases with large errors. A reliability curve on held-out faces would show whether the confidence beside the score earns its place.
- **Refuse more inputs at the door.** The gate already rejects extreme angles and blur. A stricter threshold would lower coverage and raise the hit rate on accepted photos. Reporting both coverage and accuracy would make that trade visible.

The code, weights and release notes are in [face-score-app on GitHub](https://github.com/Ressian/face-score-app), with a shorter tour on the [project page](/face-score-app.html). The companion note, [Rebuild the encoder, draw the boundary](/journal/), takes the opposite approach: open up one stage of a model and check the numbers inside it.
"""

REBUILD_TEXT = """Topic: Project note · 02 · vision encoder and decision plots
[[hero:rebuild]]

Two projects sit beside the face scorer, and they answer a question it raises: when a model gives you a number, what inside it can you check? One rebuilds the image tower of OpenCLIP ViT-B/32 in pure NumPy. The other draws a fitted Iris classifier and replays its boundary while the weights train. Both make hidden state visible.

## Rebuild the tower, check every stage

OpenCLIP's image encoder takes a 224×224 image and returns one 512-dimensional unit vector. project1-numpy-student replaces the PyTorch forward pass with array math in NumPy, using the supplied weights and reference outputs. No PyTorch, OpenCLIP or network is needed at runtime.

The shape chain is the outline:

[[exhibit:shapes]]

Each step has one thing that can go wrong. **patchify** cuts [B,3,224,224] into a 7×7 grid of 32×32 patches and flattens each in C,H,W order, giving [B,49,3072]. **split_heads** reshapes [B,N,768] into 12 heads of 64 dimensions. **attention** computes scaled dot-product scores, softmax over keys and the weighted sum of V, then merges the heads. In the block, LayerNorm uses eps 1e-5, GELU is the exact erf form, there is no LayerScale, and attention and the MLP each add a residual.

**embed** projects every patch with no bias, puts the CLS token first and adds the position embedding, moving [B,49,3072] to [B,50,768]. **encode** reads the CLS row, applies post-norm, multiplies by `visual.proj` kept in its [in,out] orientation, never transposed, and normalises the result to [B,512].

The weights file `image_encoder.npz` holds 152 tensors. Stage checks in `assets/reference_outputs.npz` compare patches, input tokens, block 0, last tokens and the final output. Internal tensors pass within 2e-4; the output passes within 2e-5.

One practical trap sits before the encoder. The saved reference outputs came from a particular Pillow build, and bicubic resize differs between Pillow versions. `check.py` can therefore fail at preprocess before any NumPy layer runs. Feeding the saved preprocessed images straight into the encoder separates the two questions: preprocessing drift and encoder correctness.

## Draw the boundary, then replay it

project2 turns a fitted classifier into six figures and one animation. Iris has 150 flowers across three classes: setosa, versicolor and virginica. `main.py` makes a 30% stratified split, 105 training and 45 validation rows with seed 42, fits the scaler on the training rows only, then fits logistic regression and a random forest. It prints validation accuracy 0.9111 for logistic regression and 0.9556 for the forest.

Four plotting functions in `tasks.py` cover the required views. Decision regions use half-integer contour levels so three classes get three bands: K classes need K+1 boundaries. Class-probability panels share one Normalize(0,1) colour scale, so the three maps compare directly. The 3D plane solves w·x + b = 0 for one feature and draws the P = 0.5 surface. The 3D probability view colours a grid of probes by predicted probability. Task 1 runs once per classifier, which is why four functions produce six figures.

[[exhibit:iris]]

The optional Task 4 is a Learning Replay. `learning_states.npz` stores 301 weight and bias snapshots, one per epoch. `draw_frame` classifies the same 19,200-point probe grid at each snapshot with `argmax(grid @ w + b)`, using the training scaler so the grid matches the fitted features. Only the parameters change between frames, so any movement in the boundary comes from training. Frames 0, 5, 10 through 300 give 61 frames; PillowWriter encodes them at 12 fps into a GIF of about 4.9 seconds. Accuracy rises from 26.7% at epoch 0 to 68.9% at epoch 15 and 91.1% at epoch 300.

## The same lesson in two forms

The face scorer checks a claim from the outside: a held-out set, a target, a second domain. These two projects open the box from the inside. A tensor check says which stage of the encoder broke. A replay frame says what the boundary looked like at epoch 15. The probe grid in the 3D plot and the 19,200 points in the replay are synthetic petal sizes. They isolate the model's rule from the dataset's scatter.

> A model becomes easier to argue with when you can point to the tensor, the frame or the held-out row behind your claim.

The code for both projects sits on GitHub: [project1-numpy-student](https://github.com/Ressian/project1-numpy-student) and [project2](https://github.com/Ressian/project2). Shorter tours are on the [NumPy encoder page](/project1-numpy-student.html) and the [Iris plotting page](/project2.html). The first note, [the face scorer that missed its target](/journal/), closes the loop with the outside view.
"""

ARTICLES = [
    {
        "title": "What the face scorer learned from missing its target",
        "date_added": datetime(2026, 12, 15, 9, 0, tzinfo=timezone.utc),
        "owner": "mina",
        "text": FACE_SCORE_TEXT,
    },
    {
        "title": "Rebuild the encoder, draw the boundary: two ways to see a model",
        "date_added": datetime(2026, 12, 9, 9, 0, tzinfo=timezone.utc),
        "owner": "mina",
        "text": REBUILD_TEXT,
    },
]
