import argparse
import csv
import io
from pathlib import Path
from urllib.parse import urlsplit
from flask import Flask, Response, jsonify, render_template, request
from monitor import FIELDS, Monitor
from sources import Replay, Vision

ROOT = Path(__file__).resolve().parent


def create_app(monitor):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=8192, TRUSTED_HOSTS=["localhost","127.0.0.1"])

    @app.before_request
    def local_actions():
        if request.method == "POST":
            origin = request.headers.get("Origin")
            if not request.is_json or (origin and urlsplit(origin).netloc != request.host):
                return jsonify(error="Use the local dashboard to send controls."), 403

    @app.after_request
    def fresh(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def dashboard():
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        return jsonify(monitor.status())

    @app.get("/api/alerts")
    def alerts():
        with monitor.lock:
            return jsonify(session=monitor.session, alerts=list(monitor.history), total=monitor.total)

    @app.post("/api/<action>")
    def control(action):
        try:
            if action == "calibrate":
                data = request.get_json()
                if not isinstance(data,dict) or set(data) != {"zone","limit"}:
                    raise ValueError("Calibration needs a zone and a crowd limit.")
                monitor.configure(data)
            elif action == "start":
                monitor.start()
            elif action == "stop":
                monitor.stop()
            elif action == "open":
                monitor.open()
            else:
                return jsonify(error="Unknown action."),404
        except (OSError, ValueError) as exc:
            return jsonify(error=str(exc)),400
        return jsonify(ok=True)

    @app.get("/alerts.csv")
    def download():
        with monitor.lock:
            if monitor.log.exists():
                body = monitor.log.read_bytes()
            else:
                output = io.StringIO()
                csv.writer(output).writerow(FIELDS)
                body = output.getvalue()
        return Response(body,mimetype="text/csv",headers={
            "Content-Disposition":f"attachment; filename={monitor.log.name}"})
    return app


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--video",type=Path)
    group.add_argument("--camera",type=int)
    group.add_argument("--demo",action="store_true")
    parser.add_argument("--device",choices=["cpu","cuda:0","auto"],default="auto")
    parser.add_argument("--model",default=str(ROOT/"models"/"yolo11n-pose.pt"))
    parser.add_argument("--crowd-model", type=Path, default=None,
                        help="Optional local person detection weights for aggregate counting.")
    parser.add_argument("--port",type=int,default=5000)
    args = parser.parse_args()
    if args.crowd_model is not None and not args.crowd_model.is_file():
        parser.error("Crowd model file does not exist.")
    demo = args.video is None and args.camera is None
    if demo:
        factory, key, label = Replay, "replay:1", "Scripted review replay"
    else:
        camera = args.camera is not None
        if not camera and not args.video.is_file():
            parser.error("Video file does not exist.")
        if camera and args.camera < 0:
            parser.error("Camera index must be 0 or greater.")
        source = args.camera if camera else str(args.video.resolve())
        key = ("webcam:" if camera else "video:")+str(source)
        label = f"Camera {source}" if camera else args.video.name
        def factory():
            return Vision(source, camera, args.device, args.model,
                          str(args.crowd_model.resolve()) if args.crowd_model else None)
    monitor = Monitor(factory,key,label,ROOT/"data",demo)
    monitor.open()
    try:
        create_app(monitor).run(host="127.0.0.1",port=args.port,threaded=True,use_reloader=False)
    finally:
        monitor.stop()
        monitor.thread.join(timeout=4)


if __name__ == "__main__":
    main()
