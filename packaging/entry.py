"""Frozen entry point for the packaged Pubquizzer binary (step 7).

PyInstaller bundles this tiny script; all real logic stays in the package
(7.1). The windowed build has no console, so the CLI subcommands stay
available via ``python -m pubquizzer`` from a source checkout.
"""

from pubquizzer.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
