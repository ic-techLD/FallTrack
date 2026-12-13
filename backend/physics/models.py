"""Modelos fisicos puros.

Regras deste modulo:
  * nao importa nada de interface, API, OpenCV ou armazenamento;
  * trabalha sempre em unidades do SI;
  * usa o referencial fisico: eixo Y positivo para CIMA, origem no ponto
    inicial do movimento (a conversao de pixels para metros e feita no modulo
    `trajectory`, nunca aqui).

Como o modulo e independente, ele pode ser testado sozinho:
    pytest tests/test_physics.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from .constants import AIR_DENSITY, DRAG_COEFFICIENTS, G_EARTH


# ---------------------------------------------------------------------------
# Estruturas de dados
# ---------------------------------------------------------------------------

@dataclass
class MotionState:
    """Estado instantaneo de um corpo."""

    t: float
    x: float
    y: float
    vx: float
    vy: float

    @property
    def speed(self) -> float:
        return math.hypot(self.vx, self.vy)


@dataclass
class FreeFallResult:
    """Resultado de um problema classico de queda livre."""

    fall_time: float
    final_velocity: float
    height: float
    initial_velocity: float
    gravity: float
    is_estimate: bool = True


@dataclass
class BodyProperties:
    """Propriedades fisicas do objeto analisado.

    Todos os campos sao opcionais: o modelo basico (sem arrasto) nao precisa
    de nenhum deles. Eles existem para os modelos avancados.
    """

    mass: Optional[float] = None            # kg
    width: Optional[float] = None           # m
    height: Optional[float] = None          # m
    depth: Optional[float] = None           # m
    shape: str = "irregular"
    material: Optional[str] = None
    density: Optional[float] = None         # kg/m^3
    drag_coefficient: Optional[float] = None
    frontal_area: Optional[float] = None    # m^2

    def effective_drag_coefficient(self) -> float:
        if self.drag_coefficient is not None:
            return self.drag_coefficient
        return DRAG_COEFFICIENTS.get(self.shape, DRAG_COEFFICIENTS["irregular"])

    def effective_frontal_area(self) -> Optional[float]:
        """Area frontal em m^2, estimada a partir das dimensoes se preciso."""
        if self.frontal_area is not None:
            return self.frontal_area
        if self.shape == "esfera" and self.width:
            return math.pi * (self.width / 2.0) ** 2
        if self.width and self.height:
            return self.width * self.height
        return None


# ---------------------------------------------------------------------------
# 1. Cinematica basica (MUV / queda livre)
# ---------------------------------------------------------------------------

def position_at(t: float, y0: float = 0.0, v0: float = 0.0,
                a: float = -G_EARTH) -> float:
    """y(t) = y0 + v0*t + a*t^2/2"""
    return y0 + v0 * t + 0.5 * a * t * t


def velocity_at(t: float, v0: float = 0.0, a: float = -G_EARTH) -> float:
    """v(t) = v0 + a*t"""
    return v0 + a * t


def velocity_from_displacement(v0: float, a: float, displacement: float) -> float:
    """Equacao de Torricelli: v^2 = v0^2 + 2*a*dy. Retorna |v|."""
    value = v0 * v0 + 2.0 * a * displacement
    return math.sqrt(value) if value > 0 else 0.0


def free_fall(height: float, v0: float = 0.0, g: float = G_EARTH) -> FreeFallResult:
    """Queda a partir de `height` metros com velocidade inicial `v0` para baixo.

    Convencao de entrada amigavel ao usuario: `height` e `v0` sao positivos
    quando o objeto cai. Internamente resolvemos
        0 = height - v0*t - g*t^2/2
    pela formula de Bhaskara, tomando a raiz positiva.
    """
    if height < 0:
        raise ValueError("A altura deve ser maior ou igual a zero.")
    if g <= 0:
        raise ValueError("A gravidade deve ser maior que zero.")

    disc = v0 * v0 + 2.0 * g * height
    t = (-v0 + math.sqrt(disc)) / g
    v_final = v0 + g * t
    return FreeFallResult(
        fall_time=t,
        final_velocity=v_final,
        height=height,
        initial_velocity=v0,
        gravity=g,
    )


def height_from_time(t: float, v0: float = 0.0, g: float = G_EARTH) -> float:
    """Altura percorrida em `t` segundos de queda."""
    return v0 * t + 0.5 * g * t * t


def time_to_reach_y(y_target: float, y0: float, v0: float, a: float) -> Optional[float]:
    """Menor t > 0 tal que y(t) = y_target, ou None se nunca ocorrer."""
    c = y0 - y_target
    if abs(a) < 1e-12:
        if abs(v0) < 1e-12:
            return None
        t = -c / v0
        return t if t > 0 else None
    disc = v0 * v0 - 2.0 * a * c
    if disc < 0:
        return None
    root = math.sqrt(disc)
    candidates = [(-v0 + root) / a, (-v0 - root) / a]
    positives = [t for t in candidates if t > 1e-9]
    return min(positives) if positives else None


# ---------------------------------------------------------------------------
# 2. Trajetoria analitica (sem resistencia do ar)
# ---------------------------------------------------------------------------

def trajectory_points(x0: float, y0: float, vx0: float, vy0: float,
                      t_end: float, dt: float = 0.02,
                      g: float = G_EARTH,
                      t_start: float = 0.0) -> List[MotionState]:
    """Gera a trajetoria analitica do lancamento obliquo / queda livre."""
    if t_end <= t_start:
        return []
    steps = max(2, int((t_end - t_start) / dt) + 1)
    out: List[MotionState] = []
    for i in range(steps):
        t = t_start + i * dt
        if t > t_end:
            t = t_end
        dtl = t - t_start
        out.append(MotionState(
            t=t,
            x=x0 + vx0 * dtl,
            y=y0 + vy0 * dtl - 0.5 * g * dtl * dtl,
            vx=vx0,
            vy=vy0 - g * dtl,
        ))
        if t >= t_end:
            break
    return out


def launch_components(speed: float, angle_deg: float) -> tuple[float, float]:
    """Decompoe uma velocidade inicial e um angulo em (vx, vy)."""
    rad = math.radians(angle_deg)
    return speed * math.cos(rad), speed * math.sin(rad)


# ---------------------------------------------------------------------------
# 3. Modelo experimental com resistencia do ar (preparado para expansao)
# ---------------------------------------------------------------------------

@dataclass
class DragModel:
    """Interface dos modelos de arrasto.

    A versao 1 usa `NoDrag` por padrao. Modelos novos (vento, arrasto linear,
    Magnus) so precisam herdar desta classe e implementar `acceleration`.
    """

    def acceleration(self, state: MotionState, g: float) -> tuple[float, float]:
        raise NotImplementedError


@dataclass
class NoDrag(DragModel):
    def acceleration(self, state: MotionState, g: float) -> tuple[float, float]:
        return 0.0, -g


@dataclass
class QuadraticDrag(DragModel):
    """Arrasto quadratico: F = 0.5 * rho * Cd * A * v^2, oposto a velocidade.

    EXPERIMENTAL. Exige massa e area frontal. Se faltar qualquer um dos dois,
    o modulo de calculo cai automaticamente para `NoDrag`.
    """

    mass: float
    frontal_area: float
    drag_coefficient: float = 0.47
    air_density: float = AIR_DENSITY
    wind_vx: float = 0.0
    wind_vy: float = 0.0

    def acceleration(self, state: MotionState, g: float) -> tuple[float, float]:
        rel_vx = state.vx - self.wind_vx
        rel_vy = state.vy - self.wind_vy
        speed = math.hypot(rel_vx, rel_vy)
        if speed < 1e-9 or self.mass <= 0:
            return 0.0, -g
        k = 0.5 * self.air_density * self.drag_coefficient * self.frontal_area
        fd = k * speed * speed
        return (-fd * rel_vx / speed / self.mass,
                -g - fd * rel_vy / speed / self.mass)


def simulate(state0: MotionState, t_end: float, dt: float = 0.005,
             g: float = G_EARTH, drag: Optional[DragModel] = None,
             stop_below_y: Optional[float] = None) -> List[MotionState]:
    """Integracao numerica por Runge-Kutta de 4a ordem.

    Usada quando ha um modelo de arrasto. Para o caso sem arrasto a solucao
    analitica de `trajectory_points` e preferivel (mais rapida e exata).
    """
    model = drag or NoDrag()
    states = [state0]
    s = state0
    n = max(1, int(t_end / dt))

    def deriv(st: MotionState) -> tuple[float, float, float, float]:
        ax, ay = model.acceleration(st, g)
        return st.vx, st.vy, ax, ay

    for _ in range(n):
        k1 = deriv(s)
        s2 = MotionState(s.t + dt / 2, s.x + k1[0] * dt / 2, s.y + k1[1] * dt / 2,
                         s.vx + k1[2] * dt / 2, s.vy + k1[3] * dt / 2)
        k2 = deriv(s2)
        s3 = MotionState(s.t + dt / 2, s.x + k2[0] * dt / 2, s.y + k2[1] * dt / 2,
                         s.vx + k2[2] * dt / 2, s.vy + k2[3] * dt / 2)
        k3 = deriv(s3)
        s4 = MotionState(s.t + dt, s.x + k3[0] * dt, s.y + k3[1] * dt,
                         s.vx + k3[2] * dt, s.vy + k3[3] * dt)
        k4 = deriv(s4)

        s = MotionState(
            t=s.t + dt,
            x=s.x + dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]),
            y=s.y + dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]),
            vx=s.vx + dt / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]),
            vy=s.vy + dt / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3]),
        )
        states.append(s)
        if stop_below_y is not None and s.y <= stop_below_y:
            break
    return states


def terminal_velocity(body: BodyProperties, g: float = G_EARTH,
                      air_density: float = AIR_DENSITY) -> Optional[float]:
    """Velocidade terminal, quando houver dados suficientes. Estimativa."""
    area = body.effective_frontal_area()
    if not body.mass or not area:
        return None
    k = 0.5 * air_density * body.effective_drag_coefficient() * area
    if k <= 0:
        return None
    return math.sqrt(body.mass * g / k)
