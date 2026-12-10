# Render en Blender: telaraña con rocío

Las gotas del render salen del modelo físico (`src/telarana.py`), cuadro por cuadro: Blender solo las dibuja.
Datos sintéticos de un modelo simplificado y no calibrado.

## Pasos (PowerShell, desde la raíz del repo, con `.venv` activo)

```powershell
# 1. Trayectorias (unos 30 s): 240 cuadros, niebla, seda con nudos
python src\telarana.py
# opcional, el mismo video con hilo liso
python src\telarana.py --modo liso

# 2. Prueba de un cuadro (rápida)
& "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" -b -P blender\escena_telarana.py -- --render --cuadro 120 --muestras 32 --res 50

# 3. Animación completa en Full HD (GPU)
& "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" -b -P blender\escena_telarana.py -- --render

# 4. Unir los cuadros en un MP4
ffmpeg -framerate 24 -i resultados\blender\cuadros\cuadro_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 -preset veryfast resultados\blender\telarana_rocio.mp4
```

Ajusta la ruta de `blender.exe` a tu versión (probado con Blender 4.2).

## Opciones de `escena_telarana.py` (después de `--`)

| Opción | Qué hace | Por defecto |
|---|---|---|
| `--datos` | Archivo de trayectorias | `resultados/trayectorias_nudos.npz` |
| `--muestras` | Calidad de Cycles | 128 |
| `--res` | Porcentaje de 1920×1080 | 100 |
| `--cuadro N` | Solo ese cuadro | todos |
| `--fstop` | Desenfoque del fondo (menor = más borroso) | 0.02 |
| `--cpu` | Forzar CPU | usa GPU (OptiX/CUDA) si hay |
| `--guardar archivo.blend` | Guarda la escena para ajustarla a mano | |

Para mover cámara o luces a mano: `blender -P blender\escena_telarana.py -- --guardar resultados\blender\telarana.blend`.
Las gotas se actualizan al mover la línea de tiempo mientras esa ventana siga abierta (las pone un script).

## Qué hay en la escena

Telaraña orbicular de unos 3 cm, seda de 8 µm de radio con nudos, gotas de agua (IOR 1.333) en Cycles,
cielo de amanecer (Nishita) con el sol bajo detrás de la red, follaje desenfocado al fondo, canaleta
colectora y un travelling lento de plano medio a detalle. 240 cuadros a 24 fps = 10 s de video que
cubren 30 min simulados de niebla.
