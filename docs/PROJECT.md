# AI-Powered Campus Guardian
### Final implementation and review notes · PMIST CSE (AI & ML)

## Problem and contribution

A campus operator watching a fixed camera needs to know when a corridor becomes crowded, when someone crosses into a chosen area, and when a person may have fallen. A frame count alone cannot describe which person triggered a rule or whether the same incident persisted. This project integrates pretrained perception, short-lived track IDs, camera-specific calibration and reviewable incident records. It processes one local video source per session.

## Review progression and research decisions

| Source supplied by the team | Requirement or finding | Implementation |
|---|---|---|
| Synopsis and zeroth review | Camera → detection → tracking → event classification → risk → alert → dashboard | Source adapter, tracked pose inference, rules, CSV writer and Flask dashboard |
| First review slides and report | Explainable campus events, person tracking, research comparison | ByteTrack association, per-person boxes, IDs, observable rule conditions |
| Second review slides and report | Recorded footage, crowd threshold, zone membership, time-stamped operator display | Webcam or file input, visible count, alerts, CSV export |
| Third review slides and report | Codes 0/1/2, risk 0/60/85, centre-point rectangle, priority and per-view calibration. Dashboard consistency needed verification | Same codes and scores, editable saved rectangle, event and image arrive in the same status update |
| Original survey paper and its similarity report | Instance counting and spatial rules were implemented; pose-based falls proposed; quantitative claims required new evidence | Keep count-based crowd rule, extend the person model to YOLO11n-pose, evaluate fall alerts independently. The similarity report supplies a copy of the text, not experimental evidence. |
| Current final build request | Add falls | New code 3, score 95; records coexist with crowd and zone alerts |

The original YOLO paper and the survey's YOLO11/COCO references motivate one-pass person localisation and pretrained features. SORT and DeepSORT describe alternative association approaches. The implementation uses the ByteTrack tracker distributed with Ultralytics. The survey's density-map crowd literature addresses dense scenes where individuals overlap; the present count measures visible detections. The anomaly-detection literature motivates monitoring changes over time. A generic anomaly score cannot directly explain which campus rule fired.

The cited multimodal surveillance paper motivates combining alerts from several event types in one operator workflow. The 2026 fall paper uses a YOLO pose front end and a trained temporal transformer. This project uses the pose front end with an explicit temporal rule. It has its own validation results and does not inherit the paper's metrics.

## Algorithm and event contract

1. Open a camera index or local video. Show its first frame for calibration. Store the crowd limit and rectangle per source. Video paths distinguish views; a camera moved to a new position needs recalibration.
2. Run the included YOLO11n-pose network at input size 640 on each processed frame. Pass boxes to ByteTrack at confidence 0.15, retain returned people with box confidence ≥0.30. The inference API provides a box, COCO joints, and a track ID when available. IDs are temporary within a session.
3. Let N be the number of retained boxes in the current frame. Crowd is active when N ≥ L, initially L = 5. Given box (left, top, right, bottom) in a W × H image, evaluate its centre at ((left + right)/(2W), (top + bottom)/(2H)). The restricted condition is true if both coordinates are within the saved rectangle, boundaries included. This matches the review's centre convention. It can behave differently from a person's feet near a doorway.
4. Estimate shoulder and hip midpoints from available left/right joints with confidence ≥0.45. Record an upright baseline when the torso is predominantly vertical, its vertical span exceeds 12% of box height and the box is taller than wide. A candidate requires an upright baseline in the previous 1.6 s, centre descent ≥18% of baseline height, a box wider than 1.05× its height and a torso whose horizontal span exceeds 1.25× its vertical span (torso length >4 pixels). Confirm the sideways transition after 0.5 s of qualifying observations. A second rule covers a forward collapse that can keep a tall box. From the oldest valid upright nose/hip sample in the last second, require a nose drop ≥55% and a hip drop ≥25% of that reference box height, with the nose near or below hip level (within 12% height) and a predominantly horizontal torso. Require 0.15 s of this evidence. This branch was developed after inspecting a miss on public clip fall-01. A third path uses the person's standing scale across the preceding 1.8 s. It requires box height to decrease to at most 70% of standing height, box width to reach its height, centre descent ≥17% and shoulder descent ≥30% of standing height, with a tilted torso or a predominantly horizontal shoulder-to-ankle axis. A wide box must persist for 0.35 s. This path can bridge lost joints after the observed collapse while the same track remains visible. Missing joints break pending confirmation in the other two paths. A track unseen for over 0.75 s loses its baseline. Thresholds are engineering defaults. Person already prone at first observation produces no transition alert.
5. Display the highest active priority. Log onset of every concurrent event, grouped by event and track, with a one-second re-arm gap. Crowd is scene-level. A zone detection without an ID is logged with a blank track. Track changes can split one physical incident. Source time uses frame index / nominal FPS for constant-frame-rate recordings and a monotonic clock for webcams. The CSV UTC timestamp indicates processing time.
6. The local dashboard renders the newest consistent packet. Slow browsers can skip intermediate frames while the worker visits every decoded video frame. Ended and Stopped retain the last analysed frame and its values. Reopen creates a new session. Export includes earlier sessions for the same real/replay log file.

| ID | Label | Score | Meaning |
|---|---|---:|---|
| 0 | Normal | 0 | No active rule |
| 1 | Crowd | 60 | Count reached configured limit |
| 2 | Restricted zone | 85 | Person centre in selected rectangle |
| 3 | Possible fall | 95 | Same tracked person completed the posture sequence |

These are operator review priorities. Box confidence and rule score have different meanings. Violence recognition, biometric identification, remote notification and multi-camera orchestration are outside the implemented scope.

## Evidence, validation and limitations

See VALIDATION.md for executed checks. Use evaluate.py with a hand-labelled clip manifest to reproduce clip-level event metrics. For a campus evaluation, split by recording session or location before adjusting thresholds. Include ordinary walking, sitting, bending, lying down, low lighting, overlap, people just outside the rectangle and clips near the crowd boundary. For each camera, hold out clips that were not used to choose the rectangle or thresholds. Use existing labelled fall footage. Review clips with permission.

For each event, precision = TP/(TP+FP), recall = TP/(TP+FN), and F1 = 2TP/(2TP+FP+FN). Undefined denominators are returned as JSON null. Each manifest row is one independent clip, so multiple occurrences within a row count once. For count error, separately record predicted and manual counts at the same frame times and average their absolute differences. For alert delay, subtract independently annotated event onset from the first matching source timestamp. Session processing speed and alert delay are distinct measurements.

Strong occlusion may hide people; overhead perspective changes torso geometry. Track loss, movements toward the camera, or partial visibility can suppress fall detection. Fast intentional lying down may cause a false alert. Crowd count is camera-wide occupancy and does not estimate physical density. Variable-frame-rate footage should be converted to constant frame rate before evaluating event timing. Human review is necessary before responding to an alert. No raw webcam video is saved by the application; CSV records and per-source calibration remain locally in data/.

## Selected sources

- Team documents: PMIST Campus Guardian synopsis, zeroth–third review decks, first–third review reports and original survey supplied with this project.
- Redmon et al., You Only Look Once, CVPR 2016. https://doi.org/10.1109/CVPR.2016.91
- Zhang et al., ByteTrack, ECCV 2022. https://arxiv.org/abs/2110.06864
- Multimodal Smart Video Surveillance System for Real-Time Detection of Anomalous Activities. https://ieeexplore.ieee.org/document/11436593
- Benabdennour et al., Real-Time Human Fall Detection From Video Using YOLOv11 With Pose Estimation, IEEE Access, 2026. https://doi.org/10.1109/ACCESS.2026.3674843
- Ultralytics pose and tracking APIs. https://docs.ultralytics.com/tasks/pose/ and https://docs.ultralytics.com/modes/track/
- UR Fall Detection Dataset, University of Rzeszów. https://fenix.ur.edu.pl/mkepski/ds/uf.html
