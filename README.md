# AI-Powered Campus Guardian

A local, single-camera campus monitoring project for Windows. Choose a webcam or recorded clip, calibrate a restricted rectangle on its preview, and monitor crowd, zone and possible-fall events. The source code, YOLO11n-pose weights, tests and college review notes are included.

## Run on the i7 / RTX 3050 laptop

1. Extract the entire ZIP into a writable folder, for example Documents. Open **CampusGuardian**. Use a standard 64-bit Python **3.11 or 3.12** installation with pip and Tk. These scripts target those versions. You can keep other Python installations for other projects.
2. Double-click **setup.bat**. Choose **G** for the RTX 3050. Initial setup downloads PyTorch and other dependencies, so allow internet access and several GB of disk space. The installer prints the detected device and verifies the included model loads. If it prints CPU, check the NVIDIA driver and see Troubleshooting below. On a laptop without NVIDIA, choose **C**.
3. Double-click **start.bat**. Choose **1** for a webcam (usually index 0), **2** to open a video using the file picker, or **3** to practise with the scripted replay. The dashboard opens at http://127.0.0.1:5000. Keep the console open.
4. When the status reads **Ready**, set a crowd threshold. Click **Draw zone**, click two opposite corners on the displayed image, then **Save calibration**. A visible rectangle confirms the saved region. Click **Start monitoring**. Clear and save disables just the zone. You may start with no zone.
5. **Stop → Reopen source** returns to the preview. A replayed file starts from the beginning. To change to a different source, close the server with Ctrl+C and relaunch. Clicking **Export CSV** downloads the event history. After installation, ordinary inference uses local files.

## VS Code / PowerShell

Open the extracted CampusGuardian folder in VS Code. In the terminal run the following after setup. No virtual environment activation is required.

```powershell
.\.venv\Scripts\python.exe app.py --camera 0
```

Alternatives (one server at a time):

```powershell
.\.venv\Scripts\python.exe app.py --video "C:\Videos\corridor.mp4"
.\.venv\Scripts\python.exe app.py --demo
.\.venv\Scripts\python.exe app.py --camera 0 --device cpu
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Open the printed local address when using app.py directly. The GPU path uses device auto-selection by default. A webcam attached to this laptop is available to the server; the browser displays the analysed stream.

## Five-minute college demonstration

1. Open the scripted review replay. Show that the preview says **Scripted observations**. Draw the rectangle around the outlined **LAB ENTRY** door on the right. Keep the threshold at 5 and save.
2. Start. At about 3 seconds, the fifth observation triggers Crowd (60). As a centre enters the doorway, Restricted zone (85) appears. At 12.4 seconds the scripted transition triggers Possible fall (95). The event log preserves earlier events. Export CSV and show the matching source times. This is a deterministic demonstration of the application rules.
3. Switch to a real recorded corridor view. Draw its own rectangle and start. Point out the actual device, track ID, confidence, centre marker, people count and rule score. Compare a person passing outside the rectangle with someone whose centre enters it. Use a clip with a known count crossing the chosen threshold.
4. For real fall inference, use the optional public test clips below. Open **fall-02.avi**, leave the zone clear, and start. Discuss the possible-fall alert, then show **fall-01.avi** to explain how the forward-fall rule uses both head and hip movement. Do not use the scripted results as computer-vision accuracy.
5. Present the test evidence in **docs/VALIDATION.md** and the research-to-implementation mapping in **docs/PROJECT.md**. Accurately describe this as a pretrained pose detector with an integrated temporal rule.

## Reproduce the public tests / evaluate campus footage

Optional download; academic dataset hosts the videos. The helper prepares the colour half from sixteen 30 FPS recordings. Allow internet access for this step. Redistribution of those source recordings is not required for normal operation.

```powershell
.\.venv\Scripts\python.exe fetch_review_clips.py
.\.venv\Scripts\python.exe evaluate.py review_clips\labels.csv --device cpu
```

For your own labelled clips, copy the header from **docs/labels_template.csv**, then add actual rows. Paths are relative to the CSV. Use independent constant-frame-rate clips and one 0/1 label per event per clip. The zone column is either empty or contains four space-separated normalised numbers in left, top, right, bottom order. Use the same settings during review and evaluation; the values from the last dashboard save appear in the corresponding data/*.json file and /api/status. Evaluate on footage reserved for testing. First calibrate on other clips from the same fixed camera. Report misses, false positives and sample counts beside scores.

## Project contents

| File or folder | Purpose |
|---|---|
| setup.bat, start.bat, launcher.py | Windows installation and source selection |
| app.py, monitor.py | Local Flask API, single capture worker, session lifecycle, CSV logging |
| sources.py, models/ | Actual YOLO11 pose + ByteTrack pipeline, webcam/file reading, labelled scripted mode |
| rules.py | Count threshold, inclusive rectangle membership, fall state and alert suppression |
| templates/, static/ | Browser monitor, zone drawing and incident table |
| evaluate.py, fetch_review_clips.py | Clip-level evaluation and optional public examples |
| tests/ | Rule, API, persistence and real CPU inference tests |
| docs/ | Research decisions, evaluation instructions and recorded results |
| data/ | Created on first run for calibration profiles, alerts.csv and separate replay_alerts.csv |

## Troubleshooting

- **Python 3.14 or “py is not recognized”.** Install standard 64-bit Python 3.11 or 3.12 from python.org and enable the Windows launcher. Setup also tries the python command. To explicitly use a particular installation, run its full python.exe path with `-m venv .venv` from the project folder, then use the environment's python.exe for the package commands in setup.bat.
- **CUDA unavailable.** Run `nvidia-smi` and check that the NVIDIA driver recognises your card. In the project folder run `.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"`. The G installer uses the PyTorch 2.7.1 CUDA 12.6 wheel, which needs a compatible NVIDIA driver. A CPU-only build cannot use the GPU. To change an existing CPU environment to GPU, rerun setup.bat and choose G. CPU inference is available immediately if GPU detection fails.
- **Camera busy or black preview.** Close apps using the webcam, allow desktop camera access in Windows, or try index 1. A recorded MP4 avoids webcam permission dependencies.
- **Address already in use.** Close the previous console or run app.py with `--port 5050` and open http://127.0.0.1:5050.
- **Low FPS or memory error.** Close competing applications, use one fixed camera, and try a smaller input recording or CPU mode. No laptop-specific speed is assumed. If a camera moves, redraw the rectangle. Use clear full-body views for falls. “Normal” means no rule fired on the displayed frame.
- **False crowd alerts.** Compare the detected count against manual counts around the chosen threshold. A brief crossing is sufficient under the review's frame rule. Treat a camera-wide count as occupancy, not persons per square metre.
- **CSV export on Windows.** Export a copy before opening it in Excel. Keeping the live log open in software that locks writes can interrupt logging; the dashboard reports write errors.

## Model and software

The bundled weights are Ultralytics yolo11n-pose.pt from the official v8.3.0 assets release. SHA-256: 869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0. Upstream source: https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-pose.pt . Source code for the model integration: https://github.com/ultralytics/ultralytics/tree/v8.3.203 . The included LICENSE is the GNU AGPLv3 text. See the upstream licensing page for Ultralytics software and model terms: https://www.ultralytics.com/license .

The optional browser regression clicks through calibration and replay in Chromium. The application itself needs only your ordinary browser. To run the automated browser check, install Playwright in the project environment, install its Chromium browser, then run the script:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests\browser_check.py
```
