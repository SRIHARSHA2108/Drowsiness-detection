from pathlib import Path

from flask import Flask

from .routes import dashboard
from .services.camera import CameraService
from .services.events import EventStore
from .settings import load_settings


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(SECRET_KEY="dev", TESTING=False)
    if test_config:
        app.config.update(test_config)

    root = Path(__file__).resolve().parent.parent
    settings = load_settings(root / "config.yaml")
    database_path = Path(app.config.get("DATABASE", root / "instance" / "events.db"))
    database_path.parent.mkdir(parents=True, exist_ok=True)

    store = EventStore(database_path)
    camera = CameraService(settings, store)
    app.extensions["settings"] = settings
    app.extensions["event_store"] = store
    app.extensions["camera_service"] = camera
    app.register_blueprint(dashboard)

    return app

