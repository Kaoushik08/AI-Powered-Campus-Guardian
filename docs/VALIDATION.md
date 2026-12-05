# Validation record

## Automated checks

17 automated tests passed in the Linux CPU environment. The tests cover empty/four/five-person frames, inclusive zone edges, simultaneous conditions, scores, duplicate suppression, re-arming, side and forward falls, bending, missing joints, lost IDs, already-prone controls, saved settings, source isolation, stale control requests, normal stop/end, source errors, logging and CSV export. The CPU integration test encoded a repeated Ultralytics sample image as a video, decoded it, ran the bundled weights with ByteTrack, and checked track IDs, joints and zone decisions. That repeated still is a software test.

A separate headless Chromium run clicked two corners on the canvas, saved the zone, started replay, checked three incident rows and the final primary alert, then reopened the source. A second browser run processed public fall-02 with the bundled CPU model and displayed its actual fall alert. The packaged tests/browser_check.py passed against the final browser assets. Python compilation and JavaScript syntax checks passed.

## Public video evaluation

University of Rzeszów UR Fall Detection Dataset, camera 0, RGB half only. Each 320 × 240 panel was converted to a 30 FPS MJPEG stream before inference. A fresh tracker and event engine were used for every clip. Crowd limit 5, zone disabled. A clip is positive if its dataset name is a fall sequence. A prediction is positive if at least one possible-fall event fired. Timings below are elapsed video time, not delay from annotated impact.

The initial sideways-only rule detected fall-02 and missed fall-01. Inspection of development clip fall-01 informed the rapid head-and-hip descent condition. This version then missed all three falls among six additional clips 03–05. Inspection showed that shoulders and ankles could indicate a recumbent body even when the projected torso remained upright, and some pose joints disappeared after impact. A third path tracks height loss and descent before confirming a sustained wide box. The final development set therefore includes 01–05 of each class. Clips 06–08 of each class were evaluated with the final code after thresholds were fixed. This is a small within-dataset check; recording conditions and participants may overlap. It cannot establish generalisation to PMIST.

| Split | Clip | Label | First fall alert |
|---|---|---|---|
| Development | adl-01.avi | Daily activity | None |
| Development | adl-02.avi | Daily activity | None |
| Development | adl-03.avi | Daily activity | None |
| Development | adl-04.avi | Daily activity | None |
| Development | adl-05.avi | Daily activity | None |
| Held out | adl-06.avi | Daily activity | None |
| Held out | adl-07.avi | Daily activity | None |
| Held out | adl-08.avi | Daily activity | None |
| Development | fall-01.avi | Fall | 3.667 s |
| Development | fall-02.avi | Fall | 2.533 s |
| Development | fall-03.avi | Fall | 6.4 s |
| Development | fall-04.avi | Fall | 1.5 s |
| Development | fall-05.avi | Fall | None |
| Held out | fall-06.avi | Fall | 1.767 s |
| Held out | fall-07.avi | Fall | 3.633 s |
| Held out | fall-08.avi | Fall | 2.067 s |

| Split | Falls detected | Daily-activity clips with false fall alerts |
|---|---:|---:|
| Development | 4 / 5 | 0 / 5 |
| Held out | 3 / 3 | 0 / 3 |

Full per-clip results including decoded frames and observed CPU processing throughput are in public_results.json. The throughput was measured on the build host, not the RTX 3050. The public fall dataset does not supply a campus crowd/zone accuracy benchmark.

## What still needs local validation

The Windows batch files and GPU wheel selection are supplied. CPU inference, Flask and browser controls were executed on Linux. Windows installation, NVIDIA driver/CUDA detection, webcam permissions, actual campus camera angle, accuracy on campus events and sustainable laptop FPS still need on-device checks.

At the review, use the measured results above and the labelled scripted replay for their respective purposes. Score 95 is the priority assigned to a possible fall; it does not mean 95% certainty.
