"""Offline fall-rule diagnostic for authorized prerecorded test clips.
Does not modify the app, save images, or log person identifiers.
"""
import argparse
from collections import Counter
from pathlib import Path
import rules
from rules import Rules, midpoint, settings
from sources import Replay, Vision


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--video', type=Path)
    source.add_argument('--demo', action='store_true')
    parser.add_argument('--device', default='cuda:0', choices=['cpu', 'cuda:0', 'auto'])
    parser.add_argument('--model', default=str(Path(__file__).resolve().parent / 'models' / 'yolo11n-pose.pt'))
    args = parser.parse_args()
    if args.video is not None and not args.video.is_file():
        parser.error('Video does not exist. Enter the full path to your actual test clip.')
    print('Rules file:', rules.__file__, flush=True)
    print('Previous fall fix present:', hasattr(Rules, 'sustained_fall_candidate'), flush=True)
    src = Replay() if args.demo else Vision(str(args.video.resolve()), False, args.device, args.model)
    counts = Counter()
    engine = Rules()
    try:
        while True:
            frame = src.read()
            if frame is None:
                break
            t, _, people = frame
            counts['frames'] += 1
            counts['frames_with_people'] += bool(people)
            has_pose = has_upright = has_low = False
            for p in people:
                counts['observations'] += 1
                counts['missing_track_observations'] += p.track is None
                shoulder = midpoint(p.points, (5, 6))
                hip = midpoint(p.points, (11, 12))
                if shoulder is None or hip is None:
                    counts['missing_torso_observations'] += 1
                    continue
                has_pose = True
                x1, y1, x2, y2 = p.box
                h, w = max(1, y2-y1), max(1, x2-x1)
                dx, dy = abs(hip[0]-shoulder[0]), hip[1]-shoulder[1]
                has_upright |= dy > dx and dy > .12*h and h > w
                has_low |= dx > abs(dy) and w >= .85*h
            counts['frames_with_valid_torso'] += has_pose
            counts['frames_with_upright_pose'] += has_upright
            counts['frames_with_low_pose'] += has_low
            event, _, new = engine.step(people, t, src.width, src.height, settings(None, 200))
            counts['fall_event_frames'] += event == 3
            counts['fall_alert_episodes'] += sum(code == 3 for code, _ in new)
            if counts['frames'] % 100 == 0:
                print('Processed frames:', counts['frames'], flush=True)
    finally:
        src.close()
    print('\nFALL DIAGNOSTIC SUMMARY')
    for key in ('frames', 'frames_with_people', 'observations', 'missing_track_observations',
                'missing_torso_observations', 'frames_with_valid_torso', 'frames_with_upright_pose',
                'frames_with_low_pose', 'fall_event_frames', 'fall_alert_episodes'):
        print(f'{key}: {counts[key]}')
    if not counts['frames']:
        print('Result: no frames decoded.')
    elif counts['fall_alert_episodes']:
        print('Result: offline rules emitted a fall alert. Compare against the Flask session using this same clip and model.')
    elif not counts['frames_with_valid_torso']:
        print('Result: no usable shoulder/hip observations; posture evidence is missing.')
    elif not counts['frames_with_upright_pose']:
        print('Result: no upright posture observed; transition-based rules may not have enough evidence.')
    elif not counts['frames_with_low_pose']:
        print('Result: no low horizontal posture observed under the diagnostic criteria.')
    else:
        print('Result: posture evidence exists but no rule confirmed a fall. Inspect the exact test clip and confirmation logic.')


if __name__ == '__main__':
    main()
