"""Evaluate independent pre-labelled constant-frame-rate video clips.
Manifest columns: video,zone,limit,expected_crowd,expected_zone,expected_fall
zone is empty or four space-separated normalised numbers; flags are 0/1.
"""
import argparse
import csv
import json
import time
import sys
from pathlib import Path
from rules import Rules, settings, EVENTS
from sources import Vision

def evaluate(manifest, model, device):
    stats = {i:[0,0,0] for i in (1,2,3)}
    runs = []
    with manifest.open(encoding="utf-8-sig",newline="") as f:
        for row in csv.DictReader(f):
            path = manifest.parent / row["video"]
            cfg = settings(list(map(float,row["zone"].split())) or None,int(row["limit"]))
            expected = [int(row[k]) for k in ("expected_crowd","expected_zone","expected_fall")]
            if any(v not in (0,1) for v in expected):
                raise ValueError("Use 0 or 1 for each expected event.")
            print(f"Evaluating {path.name}",file=sys.stderr,flush=True)
            source = Vision(str(path),False,device,model)
            rules, detected, frames = Rules(), {}, 0
            tick = time.perf_counter()
            try:
                while True:
                    packet = source.read()
                    if packet is None:
                        break
                    t, _, people = packet
                    _, _, events = rules.step(people,t,source.width,source.height,cfg)
                    for code, _ in events:
                        detected.setdefault(code,round(t,3))
                    frames += 1
            finally:
                source.close()
            runs.append(dict(video=row["video"],frames=frames,processing_fps=round(frames/(time.perf_counter()-tick),2),
                             expected=expected,first_alert_seconds=detected))
            for code, truth in enumerate(expected,1):
                called = code in detected
                if truth or called:
                    stats[code][0 if truth and called else 1 if called else 2] += 1
    if not runs:
        raise ValueError("Add at least one labelled video to the manifest.")
    scores = {}
    for code,(tp,fp,fn) in stats.items():
        scores[EVENTS[code][0]]=dict(tp=tp,fp=fp,fn=fn,precision=tp/(tp+fp) if tp+fp else None,
                                     recall=tp/(tp+fn) if tp+fn else None,
                                     f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)
    return dict(unit="clip-level event presence",results=runs,scores=scores)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--device",default="auto")
    parser.add_argument("--model",default=str(Path(__file__).parent/"models"/"yolo11n-pose.pt"))
    args=parser.parse_args()
    print(json.dumps(evaluate(args.manifest,args.model,args.device),indent=2))
