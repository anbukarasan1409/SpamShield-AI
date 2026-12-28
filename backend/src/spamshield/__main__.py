"""Run the API server: `python -m spamshield`.

Prefer this to the uvicorn command. Uvicorn trusts X-Forwarded-For from the local machine by
default, which would let visitors choose the address their requests are counted by.
"""

from __future__ import annotations

import argparse

import uvicorn

from spamshield.core.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(prog="spamshield", description="Run the SpamShield AI API.")
    parser.add_argument("--reload", action="store_true", help="restart when the code changes")
    options = parser.parse_args()
    settings = get_settings()
    uvicorn.run(
        "spamshield.main:app",
        host=settings.host,
        port=settings.port,
        reload=options.reload,
        proxy_headers=bool(settings.trusted_proxies),
        forwarded_allow_ips=[str(network) for network in settings.trusted_proxies],
        server_header=False,
        access_log=False,
        log_config=None,
    )


if __name__ == "__main__":
    main()
