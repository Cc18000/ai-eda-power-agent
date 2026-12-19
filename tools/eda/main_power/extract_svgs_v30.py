#!/usr/bin/env python3
"""Extract the standalone page SVGs (10 pages since v1.7 / ECO-008) from the temporary SVG zip bundle.

v3.0 ECO-013: hardware/eda/main_power_v30 keeps only the individual
Schematic_main_power_<page>.svg files; verify_main.py reads those files and
never depends on the zip. Run this right after export_main_power.js (which
writes the temporary bundle to tools/eda/main_power/logs/svg_bundle_tmp.zip)
to refresh the standalone SVGs and remove the temporary zip.
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path
import argparse

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFAULT_OUT = REPO / "hardware" / "eda" / "main_power_v30"
TMP_ZIP = HERE / "logs" / "svg_bundle_tmp.zip"
PAGES = ["00_Block_Diagram", "01_Input_Protection", "02_FullBridge_Power", "03_GateDriver_IR2104",
         "04_Transformer_Rectifier_LC", "05_Boost_Stage", "06_Buck_Stage", "07_Sense_Protection",
         "08_Aux_Power_Isolation", "09_MCU_HMI"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output dir for standalone SVGs (default hardware/eda/main_power_v30)")
    args = ap.parse_args()
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = REPO / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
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
                    out = out_dir / f"Schematic_main_power_{pg}.svg"
                    out.write_bytes(z.read(n))
                    written.append(out.name)
    TMP_ZIP.unlink()
    legacy = out_dir / "Schematic_main_power_svg.zip"
    if legacy.exists():
        legacy.unlink()
    print(f"extracted {len(written)} standalone SVGs to {out_dir}: {', '.join(written)}")
    return 0 if len(written) == len(PAGES) else 1

if __name__ == "__main__":
    sys.exit(main())
