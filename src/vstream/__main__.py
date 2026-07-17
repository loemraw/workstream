"""Compatibility entry point for ``python -m vstream``."""

from workstream.__main__ import legacy_main

main = legacy_main


if __name__ == "__main__":
    main()
