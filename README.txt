Campus Guardian — track and restricted-zone integration test patch

Stop the server and back up the current sources.py, monitor.py and static/dashboard.js.
Copy sources.py, monitor.py, observations.py into CampusGuardian; copy static/dashboard.js into its static folder.
Do not replace rules.py (keep the successful fall-rule update), app.py, templates or CSS.
Use authorized staged or prerecorded footage only for verification.

PowerShell:
.\.venv\Scripts\python.exe -m py_compile sources.py observations.py monitor.py rules.py app.py
.\.venv\Scripts\python.exe app.py --video "campus(1).mp4" --device cuda:0 --crowd-model "trained_models/campus_person_final/weights/best.pt"

Hard-refresh the browser. Calibrate and save the test rectangle before clicking Start.
Detector IDs are anonymous session-local D- labels; pose fall IDs use P- labels. Unconfirmed detections show ID pending, still count toward crowd totals, and do not raise zone alerts until assigned a track. The zone alert is based on the bounding-box centre. Zone re-entry is rearmed after about one source second of absence. Crowd threshold behavior is unchanged. Possible fall events retain the separate pose rule and can coexist with zone events.

Testing: Python and JS syntax, six synthetic integration tests (including CSV, fall, zone and replay) and a mocked canvas rendering test passed. No real model/GPU or browser test was performed here. The model library must be tested on the target machine. IDs can change after occlusion or missed detections; no identity recognition, cross-camera matching, or guaranteed entry-to-exit continuity is provided.
