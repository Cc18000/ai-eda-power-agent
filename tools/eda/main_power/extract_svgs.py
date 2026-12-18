#!/usr/bin/env python3
"""Extract the 4 standalone page SVGs from the temporary SVG zip bundle.

ECO-006 E6-08: hardware/eda/main_power keeps only the 4 individual
Schematic_main_power_<page>.svg files; verify_main.py reads those files and
never depends on the zip. Run this right after export_main_power.js (which
writes the temporary bundle to tools/eda/main_power/logs/svg_bundle_tmp.zip)
to refresh the standalone SVGs and remove the temporary zip.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT_DIR = REPO / "hardware" / "eda" / "main_power"
TMP_ZIP = HERE / "logs" / "svg_bundle_tmp.zip"
PAGES = ["01_Input_Inv_T1", "02_Rect_Boost_Buck_Out", "03_Aux_Isolated_Power", "04_Sense_Protect_MCU"]


def main() -> int:
    if not TMP_ZIP.exists():
        print(f"missing temporary bundle: {TMP_ZIP}", file=sys.stderr)
        return 1
    written = []
    with zipfile.ZipFile(TMP_ZIP) as z:
        for n in z.namelist():
            if not n.lower().endswith(".svg"):
                continue
            for idx, pg in enumerate(PAGES, 1):
                if f"_{idx}-{pg}_" in n:
                    out = OUT_DIR / f"Schematic_main_power_{pg}.svg"
                    out.write_bytes(z.read(n))
                    written.append(out.name)
    TMP_ZIP.unlink()
    # never keep a legacy bundle in the deliverable directory
    legacy = OUT_DIR / "Schematic_main_power_svg.zip"
    if legacy.exists():
        legacy.unlink()
    print(f"extracted {len(written)} standalone SVGs: {', '.join(written)}")
    return 0 if len(written) == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
