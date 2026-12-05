"""Sources produce one image and its observations. Replay requires no model."""
import base64
import math
import time
from rules import Person
from observations import match_boxes


def jpeg(frame, cv):
    ok, buf = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 78])
    if not ok:
        raise RuntimeError("Could not encode the image.")
    return "data:image/jpeg;base64," + base64.b64encode(buf).decode("ascii")


class Replay:
    width, height, fps, device = 800, 450, 10, "Scripted observations"
    def __init__(self):
        self.index = 0

    def read(self, preview=False):
        t = self.index/self.fps
        if t >= 18:
            return None
        count = 5 if 3 <= t < 9 else 1
        people = []
        for i in range(count):
            x = (110+int(min(1, max(0, (t-7)/2))*510)) if i == 0 else 100+i*105
            y = 125 + (i%2)*24
            down = i == 0 and t >= 12
            box = (x-22,y,x+22,y+150) if not down else (x-80,y+107,x+75,y+151)
            pts = [(0,0,0)]*17
            for a,b in [(5,6),(11,12)]:
                for j, off in [(a,-5),(b,5)]:
                    pts[j] = ((x+(-40 if a==5 else 16),y+128+off,.98) if down else
                              (x+off,y+(32 if a==5 else 83),.98))
            people.append(Person(i+1, box, .98, tuple(pts)))
        if not preview:
            self.index += 1
        return t, None, people

    def close(self):
        pass


class Vision:
    def __init__(self, source, camera, device, model, crowd_model=None):
        import cv2
        import torch
        from ultralytics import YOLO
        self.cv = cv2
        self.camera = camera
        self.device = ("cuda:0" if torch.cuda.is_available() else "cpu") if device=="auto" else device
        if self.device.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError("CUDA unavailable. Run the GPU setup or select CPU.")
        self.model = YOLO(model)
        self.crowd_model = None
        self.crowd_count = None
        self.crowd_boxes = []
        self.detector_people = None
        self.raw_detector_people = None
        if self.device == "cpu":
            # The inference backend sets its own pool size during initialisation.
            # Limit CPU contention with capture, Flask and the local browser.
            def limit_threads(_predictor):
                if torch.get_num_threads() > 2:
                    torch.set_num_threads(2)
            self.model.add_callback("on_predict_start", limit_threads)
        if self.model.task != "pose":
            raise ValueError("Select a YOLO pose model such as yolo11n-pose.pt.")
        if crowd_model is not None:
            self.crowd_model = YOLO(crowd_model)
            if self.crowd_model.task != "detect":
                raise ValueError("Select a YOLO detection model for --crowd-model.")
            if self.crowd_model.names.get(0) != "person":
                raise ValueError("The crowd model must use class 0 for person.")
            if self.device == "cpu":
                self.crowd_model.add_callback("on_predict_start", limit_threads)
            # Snapshot detections before Ultralytics' tracking callback filters them.
            # This keeps the aggregate count and visible raw detections independent
            # of whether a short-lived track has been assigned yet.
            self.crowd_model.add_callback("on_predict_postprocess_end", self.capture_raw)
        self.cap = cv2.VideoCapture(int(source) if camera else source)
        try:
            ok, self.first = self.cap.read()
            if not ok:
                raise OSError("Cannot read the source. Check the video path or close other webcam apps.")
            self.height, self.width = self.first.shape[:2]
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            self.fps = fps if math.isfinite(fps) and 1 <= fps <= 240 else 25.
            self.index = 0
            self.start = None
            if self.crowd_model is not None:
                # Initialise both trackers before real observations. ByteTrack's
                # process-wide ID counter can reset when a new tracker starts.
                blank = self.first.copy()
                blank[:] = 0
                for net, confidence in ((self.model,.15),(self.crowd_model,.25)):
                    net.track(blank, persist=True, tracker="bytetrack.yaml",
                              classes=[0], conf=confidence, imgsz=640,
                              device=self.device, verbose=False)
                self.raw_detector_people = None
        except BaseException:
            self.cap.release()
            raise

    @staticmethod
    def observations(result):
        boxes = result.boxes
        if boxes is None:
            return []
        ids = boxes.id.cpu().tolist() if boxes.id is not None else [None]*len(boxes)
        return [Person(int(i) if i is not None else None, tuple(b), float(c))
                for b,c,i in zip(boxes.xyxy.cpu().tolist(), boxes.conf.cpu().tolist(), ids)]

    def capture_raw(self, predictor):
        if predictor.results:
            self.raw_detector_people = self.observations(predictor.results[0])

    def read(self, preview=False):
        cv = self.cv
        if preview:
            return 0., jpeg(self.first, cv), []
        if self.index == 0 and not self.camera:
            frame = self.first
        else:
            ok, frame = self.cap.read()
            if not ok:
                if self.camera:
                    raise OSError("Camera disconnected. Close the session and reconnect.")
                total = self.cap.get(cv.CAP_PROP_FRAME_COUNT)
                if total > 0 and self.index + 1 < total:
                    raise OSError("Video decoding stopped before the last frame.")
                return None
        now = time.monotonic()
        if self.start is None:
            self.start = now
        self.height, self.width = frame.shape[:2]
        t = now-self.start if self.camera else self.index/self.fps
        self.index += 1
        result = self.model.track(frame, persist=True, tracker="bytetrack.yaml",
                                  classes=[0], conf=.15, imgsz=640, device=self.device,
                                  verbose=False)[0].cpu()
        boxes = result.boxes
        people = []
        if boxes is not None:
            ids = boxes.id.tolist() if boxes.id is not None else [None]*len(boxes)
            poses = result.keypoints.data.tolist() if result.keypoints is not None else []
            for i,(bounds, score, track) in enumerate(zip(boxes.xyxy.tolist(), boxes.conf.tolist(), ids)):
                if score >= .30:
                    people.append(Person(int(track) if track is not None else None,
                                         bounds, score, poses[i] if i<len(poses) else ()))
        # Independent, anonymous, session-local detector tracks for authorized
        # test footage; no face matching or cross-camera identity association.
        if self.crowd_model is not None:
            self.raw_detector_people = None
            crowd_result = self.crowd_model.track(
                frame, persist=True, tracker="bytetrack.yaml", classes=[0],
                conf=.25, imgsz=640, device=self.device, verbose=False
            )[0]
            tracked = self.observations(crowd_result)
            raw = self.raw_detector_people
            if raw is None:
                raw = tracked
            assigned = [p for p in tracked if p.track is not None]
            pairs = match_boxes(raw, assigned)
            self.detector_people = [Person(assigned[pairs[i]].track if i in pairs else None,
                                           p.box, p.confidence)
                                    for i,p in enumerate(raw)]
            self.crowd_count = len(raw)
            self.crowd_boxes = []  # One overlay per raw detection, not two streams.
        else:
            self.detector_people = None
            self.crowd_boxes = []
            self.crowd_count = len(people)
        h, w = frame.shape[:2]
        if w > 960:
            frame = cv.resize(frame, (960, max(1,round(h*960/w))))
        return t, jpeg(frame, cv), people

    def close(self):
        self.cap.release()
