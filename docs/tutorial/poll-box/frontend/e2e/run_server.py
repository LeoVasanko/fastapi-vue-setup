"""Run the selected tutorial-stage application for end-to-end tests."""

import os

os.environ["FASTAPI_VUE"] = "POLL_BOX"

from fastapi_vue import server  # noqa: E402

server.run(
    os.environ.get("POLL_BOX_APP", "poll_box.app:app"),
    listen=[f"0.0.0.0:{os.environ['POLL_BOX_BACKEND_PORT']}"],
    server_header=False,
)
