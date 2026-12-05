import csv
import io
import tempfile
import time
import unittest
from pathlib import Path
from app import create_app
from monitor import Monitor
from sources import Replay


class FastReplay(Replay):
    def __init__(self):
        super().__init__()
        self.closed=False

    def read(self,preview=False):
        packet=super().read(preview)
        # Keep the original source clock but deliver frames quickly in tests.
        if packet:
            return (self.index/10 if not preview else 0,packet[1],packet[2])
        return None

    def close(self):
        self.closed=True


class SystemTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source=FastReplay()
        self.monitor=Monitor(lambda:self.source,"demo","Replay",self.tmp.name,True)
        self.monitor.open()
        self.addCleanup(self.shutdown)
        self.web=create_app(self.monitor).test_client()
        self.wait("Ready")

    def shutdown(self):
        self.monitor.stop()
        self.monitor.thread.join(3)

    def wait(self,phase):
        end=time.monotonic()+5
        while time.monotonic()<end:
            if self.monitor.status()["phase"]==phase:
                return
            time.sleep(.005)
        self.fail(str(self.monitor.status()))

    def test_routes_preview_and_export(self):
        self.assertEqual(self.web.get("/").status_code,200)
        self.assertEqual(self.web.get("/api/status").json["phase"],"Ready")
        self.assertIn(b"event_id",self.web.get("/alerts.csv").data)
        self.assertEqual(self.web.post("/api/start",json={},headers={"Origin":"https://elsewhere.invalid"}).status_code,403)

    def test_profile_validation_and_persistence(self):
        self.assertEqual(self.web.post("/api/calibrate",json={"zone":[],"limit":5}).status_code,400)
        cfg={"zone":[.7,.3,.9,.8],"limit":5}
        self.assertEqual(self.web.post("/api/calibrate",json=cfg).status_code,200)
        second=Monitor(Replay,"demo","Replay",self.tmp.name,True)
        self.assertEqual(second.config,cfg)
        self.assertIsNone(Monitor(Replay,"other","Other",self.tmp.name).config["zone"])

    def test_stop_and_release(self):
        self.web.post("/api/stop",json={})
        self.wait("Stopped")
        self.assertTrue(self.source.closed)

    def test_end_to_end_alert_log(self):
        # Speed up playback without changing Replay's own observation timestamps.
        original=self.source.read
        def accelerated(preview=False):
            self.source.fps=10
            p=original(preview)
            self.source.fps=1000
            return p
        self.source.read=accelerated
        self.web.post("/api/calibrate",json={"zone":[.7,.3,.9,.8],"limit":5})
        self.assertEqual(self.web.post("/api/start",json={}).status_code,200)
        self.wait("Ended")
        state=self.web.get("/api/status").json
        self.assertEqual(state["total"],3)
        rows=list(csv.DictReader(io.StringIO(self.web.get("/alerts.csv").data.decode())))
        self.assertEqual([r["event_id"] for r in rows],["1","2","3"])
        self.assertEqual(state["alerts"][0]["risk"],95)
        self.assertTrue(self.source.closed)
        self.assertFalse((Path(self.tmp.name)/"alerts.csv").exists())

    def test_bad_source(self):
        self.shutdown()
        def fail():
            raise RuntimeError("Unavailable webcam")
        self.monitor.factory=fail
        self.monitor.open()
        self.wait("Error")
        self.assertIn("webcam",self.monitor.status()["error"])

if __name__=="__main__":
    unittest.main()
