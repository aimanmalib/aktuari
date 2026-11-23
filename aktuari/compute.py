"""`aktuari kira`: the latest stored snapshot -> the model (curves, groups, findings) and the asset catalogue."""

from __future__ import annotations

import json
import os
from pathlib import Path

from aktuari import catalogue, model, snapshot


class ComputeError(RuntimeError):
    pass


def compute(store, cfg: dict) -> tuple[dict, dict, snapshot.Snapshot]:
    """(model, catalogue, snapshot) from the store. The fate table uses the stored historical listings (PRD K5.3)."""
    snap = snapshot.read(store, cfg)
    if snap is None:
        raise ComputeError("no complete map run in the store yet (run `aktuari ambil` first)")
    if snap.incomplete:
        # A newer run stopped half way: counting the older complete run would publish a stale day as today's.
        raise ComputeError(
            f"the newest map run stopped half way for: {', '.join(snap.incomplete)} (run `aktuari ambil` again)"
        )
    try:
        document = model.build(
            snap.assets,
            [r.to_dict() for r in snap.receipts],
            cfg,
            snapshot_at=snap.snapshot_at,
            source_kind="store",
            data_receipts=[r.sha256 for r in snap.receipts],
            current=snap.current,
            history=snap.history,
        )
        assets = catalogue.build(
            snap.assets, cfg, snapshot_at=snap.snapshot_at, source_kind="store", parse=model.parse_moment
        )
    except (ValueError, ArithmeticError) as exc:
        # Data the statistics cannot use (no asset on the curve, a bad date): a message and exit 1, not a traceback.
        raise ComputeError(f"the stored snapshot cannot be computed: {exc}") from exc
    problems = model.check(document) + catalogue.check(assets)
    if problems:
        raise ComputeError("; ".join(problems))
    return document, assets, snap


def write_json(path: Path, document: dict) -> None:
    """Write next to the target, then rename, so a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(document, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", "utf-8"
    )
    os.replace(temporary, path)
