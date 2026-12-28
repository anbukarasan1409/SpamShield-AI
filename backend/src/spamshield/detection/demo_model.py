"""Build the demo model: `python -m spamshield.detection.demo_model`.

The demo model shows how the product works. It is trained on 70 messages and is not fit
for real use.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from spamshield.core.config import get_settings
from spamshield.detection.legacy import train_demo_model


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Build the demo model from the built-in examples.")
    parser.add_argument("--output", type=Path, default=get_settings().model_path)
    parser.add_argument("--force", action="store_true", help="replace an existing model file")
    options = parser.parse_args(arguments)
    if options.output.exists() and not options.force:
        parser.error(f"{options.output} already exists. Use --force to replace it.")
    train_demo_model(options.output)
    print(f"Demo model written to {options.output}")


if __name__ == "__main__":
    main()
