"""Legacy entry point forwarded to the shop-scoped 30-day seeder."""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from seed.seed_shop import main  # noqa: E402

if __name__ == "__main__":
    main()
