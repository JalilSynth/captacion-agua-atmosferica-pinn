"""Animaciones y figuras del modelo de gota en fibra cónica (datos SINTÉTICOS).

Uso, desde la raíz del repo:
    python src/animacion.py            # todo: animación, figuras y CSV
    python src/animacion.py --rapido   # versión corta para probar
Salidas en resultados/ (MP4 si hay ffmpeg, GIF siempre).
"""

import argparse
import shutil
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.animation import FFMpegWriter, FuncAnimation, PillowWriter  # noqa: E402
from matplotlib.collections import PatchCollection  # noqa: E402
from matplotlib.patches import Circle, Polygon  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from physics import Parametros, radio_critico, radio_fibra, simular_gota, velocidad  # noqa: E402
from simulacion import simular, tasa_colecta  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "resultados"
AGUA, FIBRA, TINTA, GRIS = "#2b8cbe", "#8c6d46", "#222222", "#9a9a9a"
NOTA = "Modelo simplificado · datos sintéticos · no calibrado con el prototipo"


def _fibra(ax, p, titulo):
    z = np.linspace(0, p.largo, 50)
    r = radio_fibra(z, p)
    pts = np.c_[np.r_[z, z[::-1]] * 1e3, np.r_[r, -r[::-1]] * 1e3]
    ax.add_patch(Polygon(pts, closed=True, color=FIBRA, lw=0))
    ax.axvline(p.largo * 1e3, color=GRIS, lw=1, ls="--")
    ax.text(p.largo * 1e3 - 0.02, -0.34, "colector", ha="right", va="bottom", fontsize=8, color=GRIS)
    ax.set_xlim(-0.05, p.largo * 1e3 + 0.05)
    ax.set_ylim(-0.36, 0.36)
    ax.set_aspect("equal")
    ax.set_yticks([])
    ax.text(-0.03, 0.35, titulo, fontsize=10, va="top", color=TINTA)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)


def animar(rapido=False):
    t_max = 30.0 if rapido else 120.0
    casos = [
        ("Fibra cónica (α = 2°): las gotas viajan a la base", Parametros()),
        ("Fibra cilíndrica (α = 0°): crecen y se quedan", Parametros().con(alpha=0.0)),
    ]
    sims = [simular(p, t_max=t_max, cada=0.2) for _, p in casos]
    fig = plt.figure(figsize=(10, 6.6), dpi=110)
    ejes = [fig.add_axes([0.04, 0.60, 0.92, 0.30]), fig.add_axes([0.04, 0.30, 0.92, 0.30])]
    ax_v = fig.add_axes([0.09, 0.08, 0.86, 0.17])
    colecciones = []
    for ax, (titulo, p) in zip(ejes, casos):
        _fibra(ax, p, titulo)
        pc = PatchCollection([], facecolor=AGUA, edgecolor="white", lw=0.4, alpha=0.9)
        ax.add_collection(pc)
        colecciones.append(pc)
    ejes[0].tick_params(labelbottom=False)
    ejes[1].set_xlabel("posición a lo largo de la fibra [mm]")
    t = np.array([f.t for f in sims[0]])
    v_max = max(s[-1].colectado for s in sims) * 1e9 * 1.1 or 1.0
    lineas = []
    for s, (titulo, _), c in zip(sims, casos, (AGUA, GRIS)):
        (ln,) = ax_v.plot([], [], color=c, lw=2, label=titulo.split(":")[0])
        lineas.append((ln, np.array([f.colectado for f in s]) * 1e9))
    ax_v.set_xlim(0, t_max)
    ax_v.set_ylim(0, v_max)
    ax_v.set_xlabel("tiempo [s]")
    ax_v.set_ylabel("agua colectada [µL]")
    ax_v.legend(frameon=False, fontsize=8, loc="upper left")
    for s in ("top", "right"):
        ax_v.spines[s].set_visible(False)
    reloj = fig.text(0.96, 0.975, "", ha="right", va="top", fontsize=10, color=TINTA)
    fig.text(0.04, 0.975, "Captación de agua: gotas sobre una fibra", fontsize=12,
             weight="bold", va="top", color=TINTA)
    fig.text(0.06, 0.012, NOTA, fontsize=7, color=GRIS)

    def cuadro(i):
        for pc, s in zip(colecciones, sims):
            f = s[i]
            pc.set_paths([Circle((z * 1e3, 0), b * 1e3) for z, b in zip(f.z, f.b)])
        for ln, v in lineas:
            ln.set_data(t[: i + 1], v[: i + 1])
        reloj.set_text(f"t = {t[i]:5.1f} s")
        return []

    anim = FuncAnimation(fig, cuadro, frames=len(t), blit=False)
    SALIDA.mkdir(exist_ok=True)
    rutas = []
    if shutil.which("ffmpeg"):
        mp4 = SALIDA / "gotas_fibra.mp4"
        anim.save(mp4, writer=FFMpegWriter(fps=30, codec="libx264",
                                          extra_args=["-pix_fmt", "yuv420p", "-preset", "veryfast"]))
        rutas.append(mp4)
    gif = SALIDA / "gotas_fibra.gif"
    fig.set_dpi(70)
    anim2 = FuncAnimation(fig, cuadro, frames=range(0, len(t), 2), blit=False)
    anim2.save(gif, writer=PillowWriter(fps=15))
    rutas.append(gif)
    plt.close(fig)
    return rutas, sims


def figura_una_gota():
    """Trayectoria de una gota: radio crítico vs. radio real, y velocidad."""
    p = Parametros()
    t, z, b, u = simular_gota(p, z0=0.1e-3, b0=8e-6, t_max=120, dt=2e-3)
    zz = np.linspace(0, p.largo, 120)
    bc = np.array([radio_critico(x, p) for x in zz])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.8), dpi=120)
    a1.plot(z * 1e3, b * 1e6, color=AGUA, lw=4, alpha=0.6, label="gota simulada")
    a1.plot(zz * 1e3, bc * 1e6, color=TINTA, ls="--", lw=1, label="radio crítico (vence el anclaje)")
    a1.text(0.6, 25, "tras arrancar, la gota avanza pegada a su radio crítico:\nel transporte lo limita la condensación",
            fontsize=7.5, color=GRIS)
    a1.set_xlabel("posición [mm]"); a1.set_ylabel("radio de la gota [µm]")
    a1.legend(frameon=False, fontsize=8)
    a2.plot(t, u * 1e6, color=AGUA, lw=1.5)
    a2.set_xlabel("tiempo [s]"); a2.set_ylabel("velocidad [µm/s]")
    for a in (a1, a2):
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
    fig.suptitle("Una gota: crece por condensación y avanza cuando vence el anclaje", fontsize=11)
    fig.text(0.01, 0.01, NOTA, fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    ruta = SALIDA / "una_gota.png"
    fig.savefig(ruta)
    plt.close(fig)
    return ruta


def barrido(rapido=False):
    """Tasa de colecta vs. ángulo y humedad. Escribe un CSV SINTÉTICO para 02_datos y la PINN."""
    angulos = [0, 1, 2, 3, 4] if not rapido else [0, 2, 4]
    humedades = [0.75, 0.80, 0.85, 0.90, 0.95] if not rapido else [0.8, 0.9]
    t_max = 120.0 if not rapido else 30.0
    filas = []
    for a in angulos:
        for rh in humedades:
            p = Parametros().con(alpha=np.deg2rad(a), rh=rh)
            for semilla in range(3 if not rapido else 1):
                f = simular(p, t_max=t_max, cada=1.0, semilla=semilla)
                filas.append((a, rh, semilla, tasa_colecta(f) * 1e9 * 3600, f[-1].n_colectadas))
    datos = np.array(filas)
    csv = SALIDA / "sintetico_colecta.csv"
    np.savetxt(csv, datos, delimiter=",", fmt=["%.1f", "%.2f", "%d", "%.4f", "%d"],
               header="# DATOS SINTETICOS generados con src/simulacion.py (no experimentales)\n"
                      "alpha_grados,rh,semilla,tasa_uL_por_hora,gotas_colectadas", comments="")
    fig, ax = plt.subplots(figsize=(6.5, 4), dpi=120)
    colores = plt.cm.Blues(np.linspace(0.35, 0.95, len(humedades)))
    for rh, c in zip(humedades, colores):
        m = datos[:, 1] == rh
        medias = [datos[m & (datos[:, 0] == a), 3].mean() for a in angulos]
        ax.plot(angulos, medias, "o-", color=c, label=f"HR = {rh:.0%}")
    ax.set_xlabel("semiángulo del cono α [°]"); ax.set_ylabel("tasa de colecta [µL/h]")
    ax.legend(frameon=False, fontsize=8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("¿Cuánto cono conviene? (barrido sintético, 1 fibra de 2 mm)", fontsize=10)
    fig.text(0.01, 0.01, NOTA, fontsize=7, color=GRIS)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    png = SALIDA / "barrido_colecta.png"
    fig.savefig(png)
    plt.close(fig)
    return csv, png


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapido", action="store_true")
    a = ap.parse_args()
    SALIDA.mkdir(exist_ok=True)
    print("figura una gota:", figura_una_gota())
    print("barrido:", barrido(a.rapido))
    rutas, _ = animar(a.rapido)
    print("animación:", *rutas)
    _ = velocidad  # API pública reexportada para los cuadernos
