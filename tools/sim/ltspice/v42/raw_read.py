#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""raw_read.py - lightweight memmap reader for LTspice uncompressed .raw (real transient)."""
import numpy as np


def read_raw(path, max_points=0):
    with open(path, "rb") as f:
        head = f.read(30000)
    h = head.decode("utf-16-le", errors="ignore")
    nvars = int(h.split("No. Variables:")[1].split()[0])
    npts = int(h.split("No. Points:")[1].split()[0])
    i = h.find("Binary:")
    j = i
    while h[j] not in (chr(13), chr(10)):
        j += 1
    if h[j] == chr(13):
        j += 1
    if h[j] == chr(10):
        j += 1
    off = j * 2
    names = []
    invar = False
    for ln in h.split(chr(10)):
        if ln.strip().startswith("Variables:"):
            invar = True
            continue
        if invar:
            parts = ln.strip().split(chr(9))
            if len(parts) >= 2 and parts[0].isdigit():
                names.append(parts[1].strip())
    dt = np.dtype([("t", "<f8"), ("v", "<f4", (nvars - 1,))])
    mm = np.memmap(path, dtype=dt, mode="r", offset=off, shape=(npts,))
    if max_points and npts > max_points:
        step = max(1, npts // max_points)
        idx = np.arange(0, npts, step)
        t = np.array(mm["t"][idx], dtype=float)
        V = np.array(mm["v"][idx], dtype=float)
        return {"t": t, "names": names, "V": V, "npts_total": npts, "sparse": True}
    return {"t": np.array(mm["t"], dtype=float), "names": names, "V": np.array(mm["v"], dtype=float),
            "npts_total": npts, "sparse": False}


def col(rd, name):
    return rd["V"][:, rd["names"].index(name) - 1]
