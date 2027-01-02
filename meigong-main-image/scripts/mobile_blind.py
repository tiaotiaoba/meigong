"""Thin compatibility shim delegating to canonical meigong/scripts/mobile_blind.py."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys


def _load_canonical():
    candidate = Path(__file__).resolve().parents[2] / "meigong" / "scripts" / "mobile_blind.py"
    if candidate.is_file():
        spec = importlib.util.spec_from_file_location("_meigong_mobile_blind", candidate)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load {candidate}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["_meigong_mobile_blind"] = mod
        spec.loader.exec_module(mod)
        return mod
    from meigong.scripts import mobile_blind as mod  # type: ignore[no-redef]
    return mod


_impl = _load_canonical()
compare = _impl.compare
main = _impl.main

if __name__ == "__main__":
    raise SystemExit(main())
