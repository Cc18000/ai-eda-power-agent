#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""raw_reader.py — minimal LTspice .raw reader (real transient data, binary or ASCII).

Works with LTspice 24/26 raw files (UTF-16LE header, uncompressed binary or ASCII).
Use `.options plotwinsize=0` in the netlist so the waveform data is not compressed.
"""
import numpy as np


class RawFile:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            raw = f.read()
        # header is UTF-16LE ("T\0i\0t\0l\0e\0...")
        is16 = raw[:2] == b"T\x00"
        hdr_txt = raw.decode("utf-16-le", errors="ignore") if is16 else raw.decode("latin-1", errors="ignore")
        # find end of header: the "Binary:" or "Values:" marker
        best = None
        for mk in ("Binary:\n", "Binary:\r\n", "Values:\n", "Values:\r\n"):
            j = hdr_txt.find(mk)
            if j >= 0 and (best is None or j < best[1]):
                best = (mk, j)
        if best is None:
            for mk in ("Binary:", "Values:"):
                j = hdr_txt.find(mk)
                if j >= 0:
                    best = (mk + "\n", j)
        if best is None:
            raise ValueError("no Binary:/Values: marker in " + path)
        mk, j = best
        self.encoding = "binary" if mk.startswith("Binary") else "ascii"
        header = hdr_txt[:j]
        # byte offset where binary payload starts
        nl = hdr_txt.find("\n", j)
        if nl < 0:
            nl = j + len(mk) - 1
        body_txt = hdr_txt[nl + 1:]
        self.nvars = None
        self.npoints = None
        self.flags = ""
        self.names = []
        in_vars = False
        for ln in header.replace("\r", "").split("\n"):
            s = ln.strip()
            low = s.lower()
            if low.startswith("no. variables:"):
                self.nvars = int(s.split(":")[1])
            elif low.startswith("no. points:"):
                self.npoints = int(s.split(":")[1])
            elif low.startswith("flags:"):
                self.flags = s.split(":", 1)[1].strip().lower()
            elif low.startswith("variables:"):
                in_vars = True
            elif in_vars and s:
                parts = s.split()
                if len(parts) >= 2 and parts[0].isdigit():
                    self.names.append(parts[1])
        self.names = self.names[: self.nvars]
        if self.encoding == "ascii":
            arr = np.fromstring(body_txt, sep=" ")
            arr = arr[: self.npoints * self.nvars].reshape(self.npoints, self.nvars)
            data = arr.T.astype(np.float64)
        else:
            payload = body_txt.encode("utf-16-le", errors="ignore") if False else None
            # compute byte offset directly from the original bytes
            marker_b = mk.encode("utf-16-le") if is16 else mk.encode("latin-1")
            kb = raw.find(marker_b)
            # newline after marker in utf-16 is 2 bytes ("\n\0"); raw.find already included "\n"
            body = raw[kb + len(marker_b):]
            # skip stray bytes until we have a plausible payload
            dbl = "double" in self.flags
            n = self.npoints * self.nvars
            if dbl:
                need = n * 8
                body = body[-need:] if len(body) >= need else body
                data = np.frombuffer(body, dtype="<f8", count=n).reshape(self.npoints, self.nvars).T.astype(np.float64)
            else:
                need = self.npoints * (8 + 4 * (self.nvars - 1))
                body = body[-need:] if len(body) >= need else body
                dt = np.dtype([("t", "<f8"), ("v", "<f4", (self.nvars - 1,))])
                arr = np.frombuffer(body, dtype=dt, count=self.npoints)
                data = np.empty((self.nvars, self.npoints), dtype=np.float64)
                data[0] = arr["t"]
                data[1:] = arr["v"].T
        self.data = {self.names[k]: data[k] for k in range(self.nvars)}

    def get(self, name):
        """Case-insensitive lookup, e.g. get('v(vbus)') or get('I(L1)')."""
        low = name.lower()
        for k in self.data:
            if k.lower() == low:
                return self.data[k]
        raise KeyError(name + " not in " + str(self.names))


if __name__ == "__main__":
    import sys
    r = RawFile(sys.argv[1])
    print(r.encoding, r.nvars, r.npoints, r.flags)
    print(r.names)
    for k, v in r.data.items():
        print(f"  {k}: n={len(v)} min={np.nanmin(v):.4g} max={np.nanmax(v):.4g} last={v[-1]:.4g}")
