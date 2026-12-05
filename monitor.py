import csv
import hashlib
import json
import os
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from rules import EVENTS, Rules, settings
from observations import combine

FIELDS = ["session", "utc", "source", "seconds", "event_id", "event", "track", "risk", "severity", "count"]


class Monitor:
    def __init__(self, factory, source_id, label, folder, demo=False):
        self.factory, self.label, self.demo = factory, label, demo
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(source_id.encode()).hexdigest()[:24]
        self.profile = self.folder / (key+".json")
        self.log = self.folder / ("replay_alerts.csv" if demo else "alerts.csv")
        self.config = settings(None, 5)
        self.note = ""
        if self.profile.exists():
            try:
                self.config = settings(**json.loads(self.profile.read_text()))
            except (OSError, TypeError, ValueError):
                self.note = "Previous calibration could not be read. Please recalibrate."
        self.lock = threading.RLock()
        self.quit = threading.Event()
        self.go = threading.Event()
        self.thread = None
        self.history = deque(maxlen=80)
        self.packet = {}
        self.phase = "Idle"

    def open(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise ValueError("Source is already open.")
            self.quit.clear()
            self.go.clear()
            self.session = uuid4().hex[:12]
            self.phase = "Opening"
            self.packet = {}
            self.history.clear()
            self.total = 0
            self.error = ""
            self.thread = threading.Thread(target=self.worker, daemon=True)
            self.thread.start()

    def configure(self, cfg):
        with self.lock:
            if self.phase != "Ready":
                raise ValueError("Open a preview before changing calibration.")
            updated = settings(**cfg)
            tmp = self.profile.with_suffix(".tmp")
            tmp.write_text(json.dumps(updated))
            os.replace(tmp, self.profile)
            self.config = updated

    def start(self):
        with self.lock:
            if self.phase != "Ready":
                raise ValueError("Wait for the calibration preview.")
            self.phase = "Running"
            self.go.set()

    def stop(self):
        with self.lock:
            if self.phase in ("Running", "Opening", "Ready"):
                self.phase = "Stopping"
                self.quit.set()
                self.go.set()

    def status(self):
        with self.lock:
            return dict(self.packet, phase=self.phase, config=self.config, source=self.label,
                        demo=self.demo, note=self.note, error=self.error, alerts=list(self.history),
                        total=self.total, session=self.session)

    def worker(self):
        src = None
        final = "Stopped"
        try:
            src = self.factory()
            _, img, _ = src.read(preview=True)
            with self.lock:
                self.packet = dict(image=img, width=src.width, height=src.height,
                                   device=src.device, people=[], crowd_boxes=[], count=0, event=0, score=0, seconds=0, fps=0)
                if not self.quit.is_set():
                    self.phase = "Ready"
            self.go.wait()
            rules = Rules()
            pose_rules = Rules()
            while not self.quit.is_set():
                tick = time.perf_counter()
                frame = src.read()
                if frame is None:
                    final = "Ended"
                    break
                t, img, people = frame
                count = getattr(src, "crowd_count", None)
                if count is None:
                    count = len(people)
                event, view, new = combine(
                    rules, pose_rules, people, getattr(src, "detector_people", None),
                    t, src.width, src.height, self.config, count
                )
                proc = time.perf_counter()-tick
                with self.lock:
                    if self.quit.is_set():
                        break
                    for code, track in new:
                        self.record(t, code, track, count)
                    self.packet.update(image=img, width=src.width, height=src.height,
                                       event=event, score=EVENTS[event][1], seconds=round(t,3),
                                       people=view, crowd_boxes=getattr(src, "crowd_boxes", []),
                                       count=count, fps=round(1/max(.000001,proc),1))
                self.quit.wait(max(0, 1/src.fps-(time.perf_counter()-tick)))
        except Exception as exc:
            final = "Error"
            with self.lock:
                self.error = str(exc) or type(exc).__name__
        finally:
            try:
                if src is not None:
                    src.close()
            finally:
                with self.lock:
                    self.phase = final

    def record(self, t, code, track, count):
        name, risk, severity = EVENTS[code]
        row = dict(zip(FIELDS,[self.session,datetime.now(timezone.utc).isoformat(timespec="seconds"),
                              self.label,round(t,3),code,name,track,risk,severity,count]))
        header = not self.log.exists() or self.log.stat().st_size == 0
        with self.log.open("a",newline="",encoding="utf-8") as file:
            writer = csv.DictWriter(file,FIELDS)
            if header:
                writer.writeheader()
            writer.writerow(row)
        self.total += 1
        self.history.appendleft(row)
