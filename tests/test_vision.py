"""End-to-end inference on a repeated still. No campus-performance claim."""
import tempfile
import unittest
from pathlib import Path
from rules import Rules, settings
from sources import Vision

class VisionTests(unittest.TestCase):
    def test_real_video_cpu(self):
        import cv2
        import ultralytics
        import torch
        torch.set_num_threads(2)
        root=Path(__file__).resolve().parents[1]
        photo=cv2.imread(str(Path(ultralytics.__file__).parent/"assets"/"bus.jpg"))
        self.assertIsNotNone(photo)
        with tempfile.TemporaryDirectory() as folder:
            path=str(Path(folder)/"control.avi")
            writer=cv2.VideoWriter(path,cv2.VideoWriter_fourcc(*"MJPG"),10,(480,640))
            self.assertTrue(writer.isOpened())
            for _ in range(4):
                writer.write(cv2.resize(photo,(480,640)))
            writer.release()
            src=Vision(path,False,"cpu",str(root/"models"/"yolo11n-pose.pt"))
            try:
                self.assertTrue(src.read(preview=True)[1].startswith("data:image/jpeg;"))
                r=Rules()
                for i in range(4):
                    t,img,people=src.read()
                    self.assertAlmostEqual(t,i/10)
                    self.assertTrue(img)
                    self.assertTrue(any(p.track is not None and len(p.points)==17 for p in people))
                    event,_,_=r.step(people,t,480,640,settings([0,0,1,1],2))
                    self.assertEqual(event,2)
                self.assertIsNone(src.read())
            finally:
                src.close()
