from flask import Blueprint, Response, current_app, jsonify, render_template, request


dashboard = Blueprint("dashboard", __name__)


def camera_service():
    return current_app.extensions["camera_service"]


@dashboard.get("/")
def index():
    return render_template("index.html")


@dashboard.get("/video-feed")
def video_feed():
    return Response(camera_service().frames(), mimetype="multipart/x-mixed-replace; boundary=frame")


@dashboard.get("/api/health")
def health():
    return jsonify(service="driver-drowsiness-detection", status="ok")


@dashboard.get("/api/status")
def status():
    return jsonify(camera_service().get_status())


@dashboard.post("/api/monitoring/start")
def start_monitoring():
    success, message = camera_service().start()
    return jsonify(success=success, message=message), 200 if success else 503


@dashboard.post("/api/monitoring/stop")
def stop_monitoring():
    camera_service().stop()
    return jsonify(success=True, message="Monitoring stopped")


@dashboard.post("/api/alert/test")
def test_alert():
    success, message = camera_service().test_system_alarm()
    return jsonify(success=success, message=message), 200 if success else 500


@dashboard.get("/api/events")
def events():
    limit = request.args.get("limit", 12, type=int)
    return jsonify(current_app.extensions["event_store"].recent(limit))
