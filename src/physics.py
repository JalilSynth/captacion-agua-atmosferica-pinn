"""Modelo físico simplificado: gota sobre una fibra cónica (capilaridad vs. disipación).

AVISO: modelo de orden de magnitud con fines didácticos y para generar datos SINTÉTICOS.
Los coeficientes son plausibles pero NO están calibrados con el prototipo; validar con los
asesores y con datos experimentales antes de interpretar.

Geometría
    Fibra cónica con radio r(z) = r0 + z·tan(alpha), z medido desde la punta (z = 0)
    hacia la base (z = L), que es el colector.
    La gota se idealiza como un barril de "radio" b alrededor de la fibra, con volumen
    V = (4/3)·pi·b^3 (aproximación esférica).

Fuerzas a lo largo de la fibra (positivas hacia la base)
    Capilar (gradiente de presión de Laplace), con P(z) ~ 2γ/(r(z)+b):
        F_cap = -V · dP/dz = 2·γ·V·tan(alpha) / (r + b)^2
        (escala de Lorenceau y Quéré, J. Fluid Mech. 510, 2004)
    Gravedad, con la fibra inclinada un ángulo beta (beta > 0 = la base queda abajo):
        F_g = rho·V·g·sin(beta)
    Anclaje por histéresis del ángulo de contacto sobre el perímetro mojado 2·pi·r:
        F_pin = γ · 2·pi·r · dcos,    dcos = cos(theta_r) - cos(theta_a)
    Fricción viscosa en la línea de contacto (de Gennes, 1985), régimen sobreamortiguado:
        zeta = c_f · eta · 2·pi·r,    c_f = 3·ln(1/eps) / theta
        U = sign(F) · max(|F| - F_pin, 0) / zeta,   F = F_cap + F_g

Crecimiento por condensación
    db/dt = k_c · S,   S = max(RH - RH_crit, 0)
    k_c es un coeficiente efectivo de condensación [m/s por unidad de sobresaturación] y
    RH_crit resume el enfriamiento de la superficie (punto de rocío local). Ambos son
    parámetros "ocultos" candidatos para el problema inverso de la PINN.

Referencias
    Lorenceau, É. & Quéré, D. (2004). Drops on a conical wire. J. Fluid Mech. 510, 29-45.
    Zheng, Y. et al. (2010). Directional water collection on wetted spider silk. Nature 463, 640-643.
    de Gennes, P.-G. (1985). Wetting: statics and dynamics. Rev. Mod. Phys. 57, 827.
"""

from dataclasses import dataclass, replace

import numpy as np

G = 9.81


@dataclass(frozen=True)
class Parametros:
    """Parámetros del modelo en SI. Los valores por defecto son de orden de magnitud."""

    # fluido (agua, ~20 °C)
    gamma: float = 0.072        # tensión superficial [N/m]
    rho: float = 1000.0         # densidad [kg/m^3]
    eta: float = 1.0e-3         # viscosidad [Pa·s]
    # mojabilidad
    theta: float = np.deg2rad(30)   # ángulo de contacto de referencia [rad]
    dcos: float = 0.02              # histéresis cos(theta_r) - cos(theta_a)
    ln_eps: float = 10.0            # ln(1/eps), corte molecular de la cuña
    # geometría
    r0: float = 10e-6           # radio en la punta [m]
    alpha: float = np.deg2rad(2.0)  # semiángulo del cono [rad]
    largo: float = 2e-3         # largo de la fibra [m]
    beta: float = 0.0           # inclinación [rad]
    # condensación
    k_c: float = 1.0e-5         # coeficiente efectivo [m/s]
    rh: float = 0.85            # humedad relativa ambiente [0-1]
    rh_crit: float = 0.70       # humedad a partir de la cual condensa en la fibra [0-1]

    def con(self, **cambios) -> "Parametros":
        return replace(self, **cambios)


def radio_fibra(z, p: Parametros):
    return p.r0 + np.asarray(z) * np.tan(p.alpha)


def volumen(b):
    return 4.0 / 3.0 * np.pi * np.asarray(b) ** 3


def fuerza_capilar(z, b, p: Parametros):
    r = radio_fibra(z, p)
    return 2.0 * p.gamma * volumen(b) * np.tan(p.alpha) / (r + b) ** 2


def fuerza_gravedad(b, p: Parametros):
    return p.rho * volumen(b) * G * np.sin(p.beta)


def fuerza_anclaje(z, p: Parametros):
    return p.gamma * 2.0 * np.pi * radio_fibra(z, p) * p.dcos


def friccion(z, p: Parametros):
    c_f = 3.0 * p.ln_eps / p.theta
    return c_f * p.eta * 2.0 * np.pi * radio_fibra(z, p)


def velocidad(z, b, p: Parametros):
    """Velocidad de la gota (régimen sobreamortiguado) [m/s]. Positiva hacia la base."""
    f = fuerza_capilar(z, b, p) + fuerza_gravedad(b, p)
    neta = np.sign(f) * np.maximum(np.abs(f) - fuerza_anclaje(z, p), 0.0)
    return neta / friccion(z, p)


def tasa_crecimiento(p: Parametros):
    """db/dt [m/s] por condensación."""
    return p.k_c * max(p.rh - p.rh_crit, 0.0)


def radio_critico(z, p: Parametros, b_max=2e-3):
    """Radio mínimo de gota para vencer el anclaje en la posición z (sin gravedad).
    Devuelve np.inf si no se alcanza antes de b_max."""
    bs = np.geomspace(1e-7, b_max, 4000)
    exceso = fuerza_capilar(z, bs, p) + fuerza_gravedad(bs, p) - fuerza_anclaje(z, p)
    idx = np.argmax(exceso > 0)
    return bs[idx] if exceso[idx] > 0 else np.inf


def simular_gota(p: Parametros, z0=0.0, b0=20e-6, t_max=60.0, dt=1e-3):
    """Integra una sola gota (RK4 para z, b crece lineal). Devuelve t, z, b, U.
    Se detiene al llegar a la base (z >= largo)."""
    n = int(t_max / dt) + 1
    t = np.zeros(n); z = np.zeros(n); b = np.zeros(n); u = np.zeros(n)
    z[0], b[0], u[0] = z0, b0, velocidad(z0, b0, p)
    db = tasa_crecimiento(p)
    k = 0
    for k in range(1, n):
        bk = b[k - 1]
        bm, bn = bk + 0.5 * dt * db, bk + dt * db
        zk = z[k - 1]
        k1 = velocidad(zk, bk, p)
        k2 = velocidad(zk + 0.5 * dt * k1, bm, p)
        k3 = velocidad(zk + 0.5 * dt * k2, bm, p)
        k4 = velocidad(zk + dt * k3, bn, p)
        z[k] = zk + dt / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        b[k] = bn
        t[k] = k * dt
        u[k] = velocidad(z[k], b[k], p)
        if z[k] >= p.largo:
            break
    return t[: k + 1], z[: k + 1], b[: k + 1], u[: k + 1]
