"""Module entry point: python -m frictionledger validate|calculate|batch ... (§7.3)."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
