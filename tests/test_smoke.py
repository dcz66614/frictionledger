"""Skeleton smoke test (P050-T001).

Placeholder only: proves the package imports and pytest runs green on the
empty skeleton. Real unit tests arrive with P050-T002 onward; this file is
replaced/expanded then.
"""

import frictionledger


def test_package_imports():
    assert frictionledger.__version__ == "0.1.0"
