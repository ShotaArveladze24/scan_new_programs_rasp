"""Run the web app: python -m web [--port 8003]  (listens on 127.0.0.1 only)."""

import argparse
import logging
import os

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=int(os.environ.get("WEB_PORT", "8003")))
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run("web.app:create_app", factory=True, host="127.0.0.1", port=args.port, proxy_headers=True,
                log_level="warning")


if __name__ == "__main__":
    main()
