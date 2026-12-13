"""Estimacao dos parametros do movimento a partir dos pontos observados.

A ideia central: se o objeto esta em queda livre, a coordenada vertical em
funcao do tempo e uma PARABOLA e a horizontal e uma RETA.

    y(t) = y0 + v0y*t + a*t^2/2      -> ajuste de grau 2
    x(t) = x0 + vx*t                 -> ajuste de grau 1

Ajustando um polinomio de grau 2 aos pontos (t, y) por minimos quadrados,
o coeficiente principal vale a/2, ou seja, a gravidade medida sai direto do
video. Comparar essa gravidade medida com 9,81 m/s^2 e o melhor indicador de
qualidade que a analise tem.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence

import numpy as np


@dataclass
class AxisFit:
    """Resultado do ajuste de um eixo."""

    coefficients: List[float]   # do maior grau para o menor (padrao numpy)
    r_squared: float
    residual_std: float
    n_points: int

    def value_at(self, t: float | np.ndarray):
        return np.polyval(self.coefficients, t)


@dataclass
class MotionFit:
    """Ajuste completo do movimento no plano."""

    x0: float
    y0: float
    vx0: float
    vy0: float
    acceleration_y: float           # negativa quando o objeto cai (m/s^2)
    measured_gravity: float         # modulo, m/s^2
    fit_x: Optional[AxisFit]
    fit_y: Optional[AxisFit]
    duration: float
    n_points: int

    @property
    def r_squared_y(self) -> float:
        return self.fit_y.r_squared if self.fit_y else 0.0


def _r_squared(y: np.ndarray, y_pred: np.ndarray) -> float:
    ss_res = float(np.sum((y - y_pred) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    if ss_tot < 1e-15:
        return 1.0 if ss_res < 1e-15 else 0.0
    return max(0.0, 1.0 - ss_res / ss_tot)


def fit_axis(t: Sequence[float], values: Sequence[float], degree: int) -> Optional[AxisFit]:
    t_arr = np.asarray(t, dtype=float)
    v_arr = np.asarray(values, dtype=float)
    if t_arr.size < degree + 1:
        return None
    coeffs = np.polyfit(t_arr, v_arr, degree)
    pred = np.polyval(coeffs, t_arr)
    residuals = v_arr - pred
    dof = max(1, t_arr.size - (degree + 1))
    return AxisFit(
        coefficients=[float(c) for c in coeffs],
        r_squared=_r_squared(v_arr, pred),
        residual_std=float(np.sqrt(np.sum(residuals ** 2) / dof)),
        n_points=int(t_arr.size),
    )


def fit_motion(t: Sequence[float], x: Sequence[float], y: Sequence[float]) -> Optional[MotionFit]:
    """Ajusta o movimento. Retorna None com menos de 3 pontos."""
    t_arr = np.asarray(t, dtype=float)
    if t_arr.size < 3:
        return None

    fit_y = fit_axis(t_arr, y, 2)
    fit_x = fit_axis(t_arr, x, 1)
    if fit_y is None:
        return None

    a2, v0y, y0 = fit_y.coefficients
    accel_y = 2.0 * a2
    vx0, x0 = (fit_x.coefficients if fit_x else (0.0, float(np.asarray(x)[0])))

    return MotionFit(
        x0=float(x0),
        y0=float(y0),
        vx0=float(vx0),
        vy0=float(v0y),
        acceleration_y=float(accel_y),
        measured_gravity=abs(float(accel_y)),
        fit_x=fit_x,
        fit_y=fit_y,
        duration=float(t_arr[-1] - t_arr[0]),
        n_points=int(t_arr.size),
    )


def numeric_velocity(t: Sequence[float], values: Sequence[float]) -> List[float]:
    """Derivada numerica por diferencas centrais (np.gradient)."""
    t_arr = np.asarray(t, dtype=float)
    v_arr = np.asarray(values, dtype=float)
    if t_arr.size < 2:
        return [0.0] * t_arr.size
    return [float(v) for v in np.gradient(v_arr, t_arr)]


def smooth(values: Sequence[float], window: int = 3) -> List[float]:
    """Media movel simples, para reduzir ruido de marcacao manual."""
    arr = np.asarray(values, dtype=float)
    if window < 3 or arr.size < window:
        return [float(v) for v in arr]
    if window % 2 == 0:
        window += 1
    pad = window // 2
    padded = np.pad(arr, (pad, pad), mode="edge")
    kernel = np.ones(window) / window
    return [float(v) for v in np.convolve(padded, kernel, mode="valid")]
