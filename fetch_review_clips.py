"""Fetch sixteen optional academic URFD controls; prepare RGB-only videos locally."""
import csv
import tempfile
import urllib.request
from pathlib import Path
import cv2

BASE = "https://fenix.ur.edu.pl/mkepski/ds/data/"
CLIPS = tuple(f"{kind}-{i:02d}" for kind in ("fall","adl") for i in range(1,9))

def main():
    folder=Path(__file__).resolve().parent/"review_clips"
    folder.mkdir(exist_ok=True)
    for name in CLIPS:
        print("Preparing",name,flush=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            src=Path(tmp)/"source.mp4"
            with urllib.request.urlopen(BASE+name+"-cam0.mp4",timeout=60) as response:
                src.write_bytes(response.read())
            cap=cv2.VideoCapture(str(src))
            output=Path(tmp)/"rgb.avi"
            writer=cv2.VideoWriter(str(output),cv2.VideoWriter_fourcc(*"MJPG"),30,(320,240))
            n=0
            try:
                if not writer.isOpened():
                    raise OSError("MJPEG encoder unavailable.")
                while True:
                    ok,frame=cap.read()
                    if not ok:
                        break
                    if frame.shape[:2]!=(240,640):
                        raise ValueError("Unexpected source geometry.")
                    writer.write(frame[:,320:])
                    n+=1
                if n!=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or not n:
                    raise ValueError("Incomplete source video.")
            finally:
                cap.release()
                writer.release()
            output.replace(folder/(name+".avi"))
    with (folder/"labels.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["video","zone","limit","expected_crowd","expected_zone","expected_fall"])
        for name in CLIPS:
            writer.writerow([name+".avi","",5,0,0,int(name.startswith("fall"))])
    print("Prepared review_clips/labels.csv and sixteen RGB clips.")

if __name__=="__main__":
    main()
