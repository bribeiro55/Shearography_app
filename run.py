"""App entrypoint. Fails fast if required configuration is missing
(NF2) before it ever tries to serve a request.
"""

import sys

from app.config import ConfigError, load_config
from app.web.routes import create_app

try:
    config = load_config()
except ConfigError as exc:
    print(f"Configuration error: {exc}", file=sys.stderr)
    sys.exit(1)

app = create_app(config)

if __name__ == "__main__":
    app.run(host=config.host, port=config.port, debug=config.debug)
