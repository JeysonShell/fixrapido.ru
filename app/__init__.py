from __future__ import annotations

import os
from pathlib import Path

from flask import Flask

from .db import close_db, init_database
from .routes import bp


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="../templates",
        static_folder="../static",
    )
    default_db_path = str(Path(app.instance_path) / "app.db")

    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret-key"),
        DATABASE=os.getenv("DATABASE_PATH", default_db_path),
    )

    if test_config is not None:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    init_database(app.config["DATABASE"])

    app.teardown_appcontext(close_db)
    app.register_blueprint(bp)

    return app
