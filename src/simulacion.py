"""Simulación de muchas gotas sobre la fibra: nucleación, crecimiento, transporte,
coalescencia y colección en la base. Genera datos SINTÉTICOS (ver aviso en physics.py)."""

from dataclasses import dataclass, field

import numpy as np

from physics import Parametros, tasa_crecimiento, velocidad, volumen


@dataclass
class Estado:
    t: float = 0.0
    z: np.ndarray = field(default_factory=lambda: np.zeros(0))
    b: np.ndarray = field(default_factory=lambda: np.zeros(0))
    colectado: float = 0.0          # volumen colectado en la base [m^3]
    n_colectadas: int = 0


def _coalescer(z, b):
    """Fusiona gotas que se tocan conservando volumen; posición = centro de masa."""
    if len(z) < 2:
        return z, b
    orden = np.argsort(z)
    z, b = list(z[orden]), list(b[orden])
    i = 0
    while i < len(z) - 1:
        if z[i + 1] - z[i] < 0.9 * (b[i] + b[i + 1]):
            v1, v2 = volumen(b[i]), volumen(b[i + 1])
            z[i] = (v1 * z[i] + v2 * z[i + 1]) / (v1 + v2)
            b[i] = (3.0 * (v1 + v2) / (4.0 * np.pi)) ** (1.0 / 3.0)
            del z[i + 1], b[i + 1]
        else:
            i += 1
    return np.array(z), np.array(b)


def simular(p: Parametros, t_max=120.0, dt=5e-3, nucleacion=40.0, b0=5e-6,
            cada=0.2, semilla=0):
    """Simula y devuelve una lista de fotogramas (copias de Estado) cada `cada` segundos.

    nucleacion: gotas nuevas por milímetro de fibra por segundo (solo si hay condensación).
    """
    rng = np.random.default_rng(semilla)
    e = Estado()
    db = tasa_crecimiento(p)
    tasa = nucleacion * p.largo * 1e3 * (1.0 if db > 0 else 0.0)
    fotogramas, siguiente = [], 0.0
    pasos = int(round(t_max / dt))
    for k in range(pasos + 1):
        e.t = k * dt
        if e.t >= siguiente - 1e-12:
            fotogramas.append(Estado(e.t, e.z.copy(), e.b.copy(), e.colectado, e.n_colectadas))
            siguiente += cada
        # nucleación (Poisson)
        nuevas = rng.poisson(tasa * dt)
        if nuevas:
            e.z = np.concatenate([e.z, rng.uniform(0, p.largo, nuevas)])
            e.b = np.concatenate([e.b, np.full(nuevas, b0)])
        if len(e.z) == 0:
            continue
        # transporte (Euler, el paso es pequeño frente a la escala de movimiento) y crecimiento
        e.z = e.z + dt * velocidad(e.z, e.b, p)
        e.b = e.b + dt * db
        e.z, e.b = _coalescer(e.z, e.b)
        # colección en la base
        llegan = e.z >= p.largo
        if llegan.any():
            e.colectado += float(volumen(e.b[llegan]).sum())
            e.n_colectadas += int(llegan.sum())
            e.z, e.b = e.z[~llegan], e.b[~llegan]
    return fotogramas


def tasa_colecta(fotogramas, desde=0.5):
    """Tasa media de colecta [m^3/s] en la segunda mitad de la simulación (régimen estable)."""
    t = np.array([f.t for f in fotogramas])
    v = np.array([f.colectado for f in fotogramas])
    m = t >= desde * t[-1]
    if m.sum() < 2 or t[m][-1] == t[m][0]:
        return 0.0
    return float(np.polyfit(t[m], v[m], 1)[0])
