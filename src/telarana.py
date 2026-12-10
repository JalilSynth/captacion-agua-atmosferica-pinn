"""Telaraña orbicular con seda de nudos: misma física que web/simulador_telarana.html, vectorizada.

Exporta las gotas cuadro por cuadro para animarlas en Blender (blender/escena_telarana.py).
AVISO: modelo simplificado, coeficientes de orden de magnitud, datos SINTÉTICOS.

Uso, desde la raíz del repo:
    python src/telarana.py                       # 240 cuadros, niebla, seda con nudos
    python src/telarana.py --modo liso --rh 0.95 --cuadros 120
Salida: resultados/trayectorias_<modo>.npz
"""

import argparse
import json
from pathlib import Path

import numpy as np

GAM, RHO, ETA, G = 0.072, 1000.0, 1e-3, 9.81
THETA, LN_EPS = np.deg2rad(30), 10.0
R_UNION = 3e-6            # radio de la seda en las uniones [m]
K_HOLD = 0.03             # fracción de γ·π·b que sostiene una gota colgada
K_C = 1e-5                # coeficiente efectivo de condensación [m/s]
B_REF, B0, N0 = 10e-6, 4e-6, 0.35
B_GOTEO = np.sqrt(3 * K_HOLD * GAM / (4 * RHO * G))
N_RAYOS, N_VUELTAS, R_MIN, PASO_R = 16, 15, 3.0, 0.62   # geometría en mm


def es(t):
    """Presión de vapor de saturación (Magnus) [hPa]."""
    return 6.112 * np.exp(17.62 * t / (243.12 + t))


def geometria():
    """Segmentos de la espiral de captura (mm) y radios. Igual que la versión web."""
    segs = []
    for i in range(N_VUELTAS):
        r = R_MIN + i * PASO_R
        for k in range(N_RAYOS):
            a0, a1 = 2 * np.pi * k / N_RAYOS, 2 * np.pi * (k + 1) / N_RAYOS
            r1 = r + PASO_R / N_RAYOS
            x0, y0, x1, y1 = r * np.cos(a0), r * np.sin(a0), r1 * np.cos(a1), r1 * np.sin(a1)
            largo = np.hypot(x1 - x0, y1 - y0)
            segs.append((x0, y0, (x1 - x0) / largo, (y1 - y0) / largo, largo))
    s = np.array(segs)
    nk = np.maximum(1, np.round(s[:, 4] / 0.6)).astype(int)
    rayos = [(np.cos(2 * np.pi * k / N_RAYOS), np.sin(2 * np.pi * k / N_RAYOS)) for k in range(N_RAYOS)]
    return {"x0": s[:, 0], "y0": s[:, 1], "tx": s[:, 2], "ty": s[:, 3],
            "largo_m": s[:, 4] * 1e-3, "nudos": nk, "lam_m": s[:, 4] * 1e-3 / nk, "rayos": rayos}


class Telarana:
    def __init__(self, nudos=True, rh=0.92, t_aire=12.0, d_t=3.0, viento=0.6,
                 alfa_grados=2.0, histeresis=0.02, semilla=7):
        self.g = geometria()
        self.nudos = nudos
        self.ta = np.tan(np.deg2rad(alfa_grados))
        self.hist = histeresis
        rc = es(t_aire - d_t) / es(t_aire)
        self.S = max(rh - rc, 0.0)
        self.db = K_C * (1 + 0.6 * np.sqrt(viento)) * self.S
        self.rng = np.random.default_rng(semilla)
        self.seg = np.zeros(0, int); self.s = np.zeros(0); self.b = np.zeros(0)
        self.t, self.vol = 0.0, 0.0
        self.cum = np.cumsum(self.g["largo_m"])
        self.goteos = []   # (t, x_mm, y_mm, b) de cada gota que cae

    def _nuclear(self, h):
        n = self.rng.poisson(N0 * (self.S / 0.1) * self.cum[-1] * 1e3 * h)
        n = min(n, max(0, 5000 - len(self.s)))
        if n:
            u = self.rng.uniform(0, self.cum[-1], n)
            k = np.searchsorted(self.cum, u)
            self.seg = np.r_[self.seg, k]
            self.s = np.r_[self.s, self.rng.uniform(0, 1, n) * self.g["largo_m"][k]]
            self.b = np.r_[self.b, np.full(n, B0)]

    def _mover(self, h):
        g, k = self.g, self.seg
        self.b = self.b + self.db * h * B_REF / np.maximum(self.b, B_REF)
        V = 4 / 3 * np.pi * self.b ** 3
        lam = g["lam_m"][k]
        if self.nudos:
            u = np.mod(self.s, lam); hl = lam / 2
            r = R_UNION + (hl - np.abs(u - hl)) * self.ta
            pend = np.where(u < hl, 1.0, -1.0) * self.ta * np.maximum(0, 1 - self.b / hl)
        else:
            r = R_UNION + lam / 4 * self.ta
            pend = 0.0
        F = 2 * GAM * V * pend / (r + self.b) ** 2 - RHO * V * G * g["ty"][k]
        Fp = GAM * 2 * np.pi * r * self.hist
        zeta = 3 * LN_EPS / THETA * ETA * 2 * np.pi * r
        ds = np.clip(np.sign(F) * np.maximum(np.abs(F) - Fp, 0) / zeta * h, -1e-4, 1e-4)
        self.s = np.clip(self.s + ds, 0, g["largo_m"][k])

    def _fusionar(self):
        for _ in range(50):
            if len(self.s) < 2:
                return
            o = np.lexsort((self.s, self.seg))
            self.seg, self.s, self.b = self.seg[o], self.s[o], self.b[o]
            toca = (self.seg[1:] == self.seg[:-1]) & (np.diff(self.s) < 0.9 * (self.b[1:] + self.b[:-1]))
            if not toca.any():
                return
            i = np.flatnonzero(toca)
            i = i[np.r_[True, np.diff(i) > 1]]          # pares sin solaparse
            va, vb = self.b[i] ** 3, self.b[i + 1] ** 3
            self.s[i] = (va * self.s[i] + vb * self.s[i + 1]) / (va + vb)
            self.b[i] = np.cbrt(va + vb)
            keep = np.ones(len(self.s), bool); keep[i + 1] = False
            self.seg, self.s, self.b = self.seg[keep], self.s[keep], self.b[keep]

    def _gotear(self):
        cae = self.b > B_GOTEO
        if cae.any():
            g, k = self.g, self.seg[cae]
            x = g["x0"][k] + g["tx"][k] * self.s[cae] * 1e3
            y = g["y0"][k] + g["ty"][k] * self.s[cae] * 1e3
            for xi, yi, bi in zip(x, y, self.b[cae]):
                self.goteos.append((self.t, xi, yi, bi))
            self.vol += float((4 / 3 * np.pi * self.b[cae] ** 3).sum())
            keep = ~cae
            self.seg, self.s, self.b = self.seg[keep], self.s[keep], self.b[keep]

    def avanzar(self, T, h=0.05):
        n = max(1, int(np.ceil(T / h))); h = T / n
        for _ in range(n):
            self._nuclear(h); self._mover(h); self._fusionar(); self._gotear()
            self.t += h

    def posiciones(self):
        """x, y en mm y radio b en mm de las gotas sobre la red."""
        g, k = self.g, self.seg
        return (g["x0"][k] + g["tx"][k] * self.s * 1e3, g["y0"][k] + g["ty"][k] * self.s * 1e3, self.b * 1e3)


def exportar(args):
    w = Telarana(nudos=args.modo == "nudos", rh=args.rh, t_aire=args.t, d_t=args.dt, viento=args.viento)
    w.avanzar(args.calentar * 60)
    cuadros, conteo = [], []
    paso = args.minutos * 60 / args.cuadros
    caida = 300.0   # aceleración visual de la gota que cae [mm/s² de video], no física
    for f in range(args.cuadros):
        w.avanzar(paso)
        x, y, b = w.posiciones()
        # gotas cayendo: las que gotearon en el último segundo de video
        cx, cy, cb = [], [], []
        for (tg, gx, gy, gb) in w.goteos:
            fg = (tg - args.calentar * 60) / paso
            dtv = (f - fg) / args.fps
            if 0 <= dtv < 1.0:
                yy = gy - 0.5 * caida * dtv ** 2
                if yy > -15.4:
                    cx.append(gx); cy.append(yy); cb.append(gb * 1e3)
        xs, ys, bs = np.r_[x, cx], np.r_[y, cy], np.r_[b, cb]
        cuadros.append(np.c_[xs, ys, bs].astype(np.float32))
        conteo.append(len(xs))
    datos = np.concatenate(cuadros) if cuadros else np.zeros((0, 3), np.float32)
    inicio = np.r_[0, np.cumsum(conteo)[:-1]].astype(np.int64)
    g = w.g
    out = Path(args.salida) if args.salida else Path(__file__).resolve().parent.parent / "resultados" / f"trayectorias_{args.modo}.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    meta = dict(vars(args), aviso="DATOS SINTETICOS, modelo simplificado no calibrado",
                volumen_colectado_uL=w.vol * 1e9, b_goteo_mm=B_GOTEO * 1e3)
    np.savez_compressed(out, gotas=datos, inicio=inicio, conteo=np.array(conteo),
                        seg=np.c_[g["x0"], g["y0"], g["tx"], g["ty"], g["largo_m"] * 1e3, g["nudos"]],
                        rayos=np.array(g["rayos"]), meta=json.dumps(meta, ensure_ascii=False))
    print(f"{out} · {args.cuadros} cuadros · {datos.shape[0]} gotas-cuadro · "
          f"colectado {w.vol * 1e9:.1f} µL · máx. {max(conteo)} gotas por cuadro")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=["nudos", "liso"], default="nudos")
    ap.add_argument("--rh", type=float, default=0.99, help="humedad relativa 0-1 (niebla por defecto)")
    ap.add_argument("--t", type=float, default=9.0, help="temperatura del aire [°C]")
    ap.add_argument("--dt", type=float, default=2.0, help="enfriamiento de la seda [°C]")
    ap.add_argument("--viento", type=float, default=1.6, help="[m/s]")
    ap.add_argument("--calentar", type=float, default=15, help="minutos simulados antes del primer cuadro")
    ap.add_argument("--minutos", type=float, default=30, help="minutos simulados que cubre el video")
    ap.add_argument("--cuadros", type=int, default=240)
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--salida", default="")
    exportar(ap.parse_args())
