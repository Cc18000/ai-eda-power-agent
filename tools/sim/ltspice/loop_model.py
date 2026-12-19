#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""loop_model.py - linearised small-signal model of the v4.0 flyback CV loop
(peak-current-mode plant + pi output filter + TL431 Type-II + PC817 + COMP impedance).
Used ONLY to rank compensation candidates before switching-level LTspice runs.
"""
import numpy as np


def z_out(f, c_recp=470e-6, esr_recp=0.03, c1=470e-6, esr1=0.03, l1=220e-6, rl1=0.32):
    """small-signal impedance at VBUS of C1 || (L1 + C_RECP) (constant-current load)."""
    f = np.atleast_1d(np.asarray(f, dtype=float))
    s = 1j * 2 * np.pi * f
    zc1 = esr1 + 1 / (s * c1)
    zcr = esr_recp + 1 / (s * c_recp)
    zl = rl1 + s * l1
    return 1 / (1 / zc1 + 1 / (zl + zcr))


def loop_T(f, vin=24.0, vbus=21.21, iload=0.892, rcs=0.30, ctr=2.5, r_led=4.7e3, r_fbu=16.5e3,
           r_tl=47e3, c_tl=100e-9, c_hf=4.7e-9, r_comp=1e3, c_comp=4.7e-6, r_up=np.inf,
           c_recp=470e-6, c1=470e-6, esr=0.03, fi=126e3):
    """loop gain T(jf) (positive at DC); plant: peak-current mode, pole at fi; load = current sink."""
    f = np.atleast_1d(np.asarray(f, dtype=float))
    s = 1j * 2 * np.pi * f
    d = vbus / (vin + vbus)
    if c_tl and c_tl > 0:
        zt = r_tl + 1 / (s * c_tl) if (r_tl and r_tl > 0) else 1 / (s * c_tl)
    else:
        zt = r_tl + 0 * s
    if c_hf and c_hf > 0:
        zt = 1 / (1 / zt + s * c_hf)
    if r_comp and r_comp > 0 and c_comp and c_comp > 0:
        zc = r_comp + 1 / (s * c_comp)
    elif r_comp and r_comp > 0:
        zc = r_comp + 0 * s
    elif c_comp and c_comp > 0:
        zc = 1 / (s * c_comp)
    else:
        zc = 1e15 + 0 * s
    if not np.isinf(r_up):
        zc = 1 / (1 / zc + 1 / r_up)
    gi = (vin / vbus) * d / (3 * rcs) / (1 + 1j * f / fi)
    dil = 1 / r_led + zt / (r_fbu * r_led)
    return gi * z_out(f, c_recp=c_recp, c1=c1, esr1=esr, esr_recp=esr) * ctr * zc * dil


def analyze(kw, ctr=2.5, vin=24.0, iload=0.892, f=None):
    if f is None:
        f = np.logspace(0, 6, 8000)
    T = loop_T(f, ctr=ctr, vin=vin, iload=iload, **kw)
    mag = np.abs(T)
    ph = np.degrees(np.unwrap(np.angle(T)))
    if ph[0] > 0:
        ph = ph - 360.0
    idx = np.where((mag[:-1] > 1) & (mag[1:] <= 1))[0]
    out = {"fc": None, "pm": None}
    if len(idx):
        i = idx[-1]
        w = np.log10(mag[i]) / (np.log10(mag[i]) - np.log10(mag[i + 1]))
        out["fc"] = float(10 ** (np.log10(f[i]) + w * (np.log10(f[i + 1]) - np.log10(f[i]))))
        out["pm"] = float(180 + (ph[i] + w * (ph[i + 1] - ph[i])))
    return out


def step_resp(kw, ctr=2.5, vin=24.0, iload=0.892, di=0.3, n=1 << 15, dt=1e-4):
    """linear closed-loop Vbus deviation after a load-current step di (A) at t=0+ (FFT method)."""
    f = np.fft.rfftfreq(n, dt)
    f[0] = 1e-9
    T = loop_T(f, ctr=ctr, vin=vin, iload=iload, **kw)
    Z = z_out(f)
    Y = -di / (1j * 2 * np.pi * f) * Z / (1 + T)      # dVbus(s) = -di/s * Z/(1+T)
    Y[0] = 0
    y = np.fft.irfft(Y, n) / dt
    t = np.arange(n) * dt
    return t, y


if __name__ == "__main__":
    f = np.logspace(0, 6, 8000)
    # sanity check of the FFT step helper with a simple RC low-pass
    n = 1 << 15
    dt = 1e-4
    fk = np.fft.rfftfreq(n, dt)
    fk[0] = 1e-9
    tau = 1e-3
    Y = -1 / (1j * 2 * np.pi * fk) * (1 / (1 + 1j * 2 * np.pi * fk * tau))
    Y[0] = 0
    yk = np.fft.irfft(Y, n) / dt
    print("FFT-step sanity: y(5ms)=%.4f (expect -%.3f), y(20ms)=%.4f (expect %.3f)" % (
        yk[int(0.005 / dt)], 1 - np.exp(-5), yk[int(0.02 / dt)], -(1 - np.exp(-20))))
    print("== |Z_out| of pi filter 470u/0.03 - 220u/0.32 - 470u/0.03 ==")
    z = np.abs(z_out(f))
    m = (f > 100) & (f < 5000)
    k = np.argmax(z * m)
    print("   resonance peak %.3f ohm at %.0f Hz ; |Z|(100,200,500,700,1k,2k) = %s" % (
        z[k], f[k], ["%.3f" % x for x in np.abs(z_out(np.array([100., 200., 500., 700., 1e3, 2e3])))]))
    cases = [
        ("old fixC (C_TL 10n + R 47k, C_COMP 10n + R 10k)", dict(r_tl=47e3, c_tl=10e-9, c_hf=0, r_comp=10e3, c_comp=10e-9)),
        ("A: Rtl47k Ctl100n Chf4.7n Rc1k Cc4.7u", dict(r_tl=47e3, c_tl=100e-9, c_hf=4.7e-9, r_comp=1e3, c_comp=4.7e-6)),
    ]
    for nm, kw in cases:
        parts = []
        for ctr in (1.5, 2.5, 3.5):
            o = analyze(kw, ctr=ctr, f=f)
            parts.append("CTR%3.0f%%: fc=%6.0f Hz PM=%4.0f" % (ctr * 100, o["fc"] or 0, o["pm"] or 0))
        print("%-50s | %s" % (nm, " | ".join(parts)))
    for di, lab in ((-0.592, "load +0.592A"), (0.592, "unload -0.592A")):
        t, y = step_resp(cases[1][1], iload=0.892, ctr=2.5, di=di, n=1 << 15, dt=1e-4)
        k = np.argmax(np.abs(y))
        print("A linear step %s: peak=%.3f V at %.2f ms; y(1,2,5,10,20,50 ms)=%s" % (
            lab, y[k], t[k] * 1e3, ["%.3f" % y[int(x / 1e-4)] for x in (1e-3, 2e-3, 5e-3, 10e-3, 20e-3, 50e-3)]))
