# src

Código reutilizable del proyecto.

| Archivo | Qué hace | Estado |
|---|---|---|
| `physics.py` | Modelo simplificado de gota en fibra cónica: fuerza capilar (Laplace), anclaje por histéresis, fricción viscosa, condensación | Implementado (2026-12-10), coeficientes de orden de magnitud, **no calibrado** |
| `simulacion.py` | Muchas gotas: nucleación, crecimiento, transporte, coalescencia y colección | Implementado (2026-12-10) |
| `animacion.py` | Animación cono vs. cilindro, figura de una gota, barrido α × HR y CSV **sintético** en `resultados/` | Implementado (2026-12-10) |
| `pinn.py` | Red informada por física (directo e inverso) | Pendiente |

Correr: `python src/animacion.py` (o `--rapido`). Pruebas: `python -m unittest discover tests`.

Parámetros ocultos candidatos para el problema inverso de la PINN: `k_c` (condensación), `dcos`
(histéresis/mojabilidad), `rh_crit` (enfriamiento de la superficie) y `gamma`.
