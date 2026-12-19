#!/usr/bin/env python3
"""Extract the standalone page SVGs (8 pages v4.1 / ECO-016 + ECO-017) from the temporary SVG zip bundle.

hardware/eda/main_power_v41 keeps only the individual Schematic_main_power_<page>.svg files;
verify_main_v41.py reads those files and never depends on the zip. Run right after
export_main_power_v41.js (which writes tools/eda/main_power/logs/svg_bundle_tmp.zip)
to refresh the standalone SVGs and remove the temporary zip.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path
import argparse

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_OUT = REPO / "hardware" / "eda" / "main_power_v41"
TMP_ZIP = HERE / "logs" / "svg_bundle_tmp.zip"
PAGES = ["00_Block_Diagram", "01_Input_Protection", "02_Flyback_Primary", "03_Flyback_Secondary",
         "04_Boost_Stage", "05_Buck_Output", "06_Sense_Protection", "07_Aux_MCU_HMI"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output dir for standalone SVGs (default hardware/eda/main_power_v41)")
    args = ap.parse_args()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = REPO / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    if not TMP_ZIP.exists():
        print(f"missing temporary bundle: {TMP_ZIP}", file=sys.stderr)
        return 1
    written = []
    names = []
    with zipfile.ZipFile(TMP_ZIP) as z:
        names = z.namelist()
        used = set()
        for idx, pg in enumerate(PAGES, 1):
            hit = None
            for n in names:
                if not n.lower().endswith(".svg") or n in used:
                    continue
                if f"_{idx}-{pg}_" in n or pg in n:
                    hit = n
                    break
            if hit is None:
                continue
            used.add(hit)
            out = out_dir / f"Schematic_main_power_{pg}.svg"
            out.write_bytes(z.read(hit))
            written.append(out.name)
    TMP_ZIP.unlink()
    legacy = out_dir / "Schematic_main_power_svg.zip"
    if legacy.exists():
        legacy.unlink()
    print(f"extracted {len(written)} standalone SVGs to {out_dir}: {', '.join(written)} (zip entries: {len(names)})")
    return 0 if len(written) == len(PAGES) else 1


if __name__ == "__main__":
    sys.exit(main())
