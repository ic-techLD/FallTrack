"""Orquestracao da analise.

Este e o unico modulo que conhece, ao mesmo tempo, a trajetoria, a fisica e
as propriedades do objeto. A interface conversa com ele por dicionarios
simples, nunca com os modulos internos.

Fluxo:
    pontos + escala + tempo  ->  conversao para metros
                             ->  ajuste do movimento (minimos quadrados)
                             ->  grandezas derivadas
                             ->  previsao da trajetoria
                             ->  series para graficos
                             ->  nota de confiabilidade
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np

from ..physics import constants
from ..physics.estimator import fit_motion, numeric_velocity, smooth
from ..physics.models import (BodyProperties, MotionState, NoDrag, QuadraticDrag,
                              free_fall, simulate, terminal_velocity,
                              time_to_reach_y, trajectory_points)
from ..trajectory.trajectory import Scale, Trajectory, points_from_frames

MIN_POINTS = 3
INSUFFICIENT_DATA_MESSAGE = (
    "Não existem dados suficientes para realizar uma previsão confiável."
)


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------

@dataclass
class ObjectProperties:
    """Caracteristicas do objeto informadas pelo usuario (unidades do SI)."""

    name: str = "Objeto"
    mass: Optional[float] = None
    width: Optional[float] = None
    height: Optional[float] = None
    depth: Optional[float] = None
    shape: str = "irregular"
    material: Optional[str] = None
    density: Optional[float] = None
    initial_velocity: Optional[float] = None
    initial_height: Optional[float] = None
    initial_angle: Optional[float] = None
    notes: str = ""

    @staticmethod
    def from_dict(d: Optional[Dict[str, Any]]) -> "ObjectProperties":
        d = d or {}

        def num(key):
            v = d.get(key)
            if v in (None, "", "null"):
                return None
            try:
                return float(v)
            except (TypeError, ValueError):
                return None

        return ObjectProperties(
            name=d.get("name") or "Objeto",
            mass=num("mass"), width=num("width"), height=num("height"),
            depth=num("depth"), shape=d.get("shape") or "irregular",
            material=d.get("material") or None, density=num("density"),
            initial_velocity=num("initial_velocity"),
            initial_height=num("initial_height"),
            initial_angle=num("initial_angle"),
            notes=d.get("notes") or "",
        )

    def resolved_mass(self) -> tuple[Optional[float], str]:
        """Massa informada ou estimada por densidade x volume."""
        if self.mass:
            return self.mass, "informado"
        density = self.density
        if density is None and self.material:
            density = constants.MATERIAL_DENSITIES.get(self.material.lower())
        if density and self.width and self.height:
            depth = self.depth or self.width
            if self.shape == "esfera":
                volume = (4.0 / 3.0) * math.pi * (self.width / 2.0) ** 3
            else:
                volume = self.width * self.height * depth
            return density * volume, "estimado"
        return None, "ausente"

    def to_body(self) -> BodyProperties:
        mass, _ = self.resolved_mass()
        return BodyProperties(
            mass=mass, width=self.width, height=self.height, depth=self.depth,
            shape=self.shape, material=self.material, density=self.density,
        )


@dataclass
class AnalysisSettings:
    gravity: float = constants.G_EARTH
    use_drag: bool = False
    air_density: float = constants.AIR_DENSITY
    smooth_points: bool = True
    calibrate_scale_by_gravity: bool = True

    @staticmethod
    def from_dict(d: Optional[Dict[str, Any]]) -> "AnalysisSettings":
        d = d or {}
        return AnalysisSettings(
            gravity=float(d.get("gravity") or constants.G_EARTH),
            use_drag=bool(d.get("use_drag", False)),
            air_density=float(d.get("air_density") or constants.AIR_DENSITY),
            smooth_points=bool(d.get("smooth_points", True)),
            calibrate_scale_by_gravity=bool(d.get("calibrate_scale_by_gravity", True)),
        )


# ---------------------------------------------------------------------------
# Helpers de apresentacao
# ---------------------------------------------------------------------------

def _value(label: str, value: Optional[float], unit: str, kind: str,
           decimals: int = 2) -> Dict[str, Any]:
    """Empacota uma grandeza com unidade e a marca como informada/estimada."""
    return {
        "label": label,
        "value": None if value is None else round(float(value), decimals),
        "unit": unit,
        "kind": kind,          # "informado" | "estimado" | "medido"
        "text": "sem dados" if value is None else f"{float(value):.{decimals}f} {unit}",
    }


# ---------------------------------------------------------------------------
# Analise principal
# ---------------------------------------------------------------------------

def analyze(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Executa a analise completa.

    payload = {
      "points": [{"x":px,"y":px,"frame":n,"t":s,"source":"manual"}...],
      "scale": {"reference_pixels":.., "reference_meters":..} | null,
      "fps": float | null,
      "image_height": int | null,
      "object": {...},
      "settings": {...},
      "media": {"type":"video"|"image", "name":...}
    }
    """
    settings = AnalysisSettings.from_dict(payload.get("settings"))
    obj = ObjectProperties.from_dict(payload.get("object"))
    fps = payload.get("fps")
    fps = float(fps) if fps else None

    traj = Trajectory(
        points=points_from_frames(payload.get("points") or [], fps),
        scale=Scale.from_dict(payload.get("scale")),
        fps=fps,
        image_height=payload.get("image_height"),
    )

    warnings: List[str] = []
    n = len(traj)

    if n < MIN_POINTS:
        return _insufficient(traj, obj, settings,
                             f"São necessários pelo menos {MIN_POINTS} pontos. "
                             f"Foram marcados {n}.")

    has_time = bool(fps) or any(p.t not in (None, 0) for p in traj.points[1:])
    if not has_time:
        return _insufficient(traj, obj, settings,
                             "A mídia não possui informação de tempo. Informe o "
                             "FPS do vídeo ou o intervalo entre os pontos.")

    phys = traj.to_physical()
    t = list(phys.t)
    x = list(phys.x)
    y = list(phys.y)

    if settings.smooth_points and n >= 5:
        x = smooth(x, 3)
        y = smooth(y, 3)

    fit = fit_motion(t, x, y)
    if fit is None:
        return _insufficient(traj, obj, settings,
                             "Não foi possível ajustar um modelo aos pontos.")

    # --- calibracao de escala pela gravidade -------------------------------
    scale_kind = "informado" if phys.has_scale else "ausente"
    meters_per_pixel = traj.scale.meters_per_pixel if traj.scale else None

    if not phys.has_scale and settings.calibrate_scale_by_gravity:
        # y estava em pixels. Se o movimento e queda livre, |a_px| corresponde
        # a g. Logo: metros por pixel = g / |a_px|.
        if abs(fit.acceleration_y) > 1e-6:
            meters_per_pixel = settings.gravity / abs(fit.acceleration_y)
            traj.scale = Scale(reference_pixels=1.0, reference_meters=meters_per_pixel)
            scale_kind = "estimado"
            phys = traj.to_physical()
            t, x, y = list(phys.t), list(phys.x), list(phys.y)
            if settings.smooth_points and n >= 5:
                x, y = smooth(x, 3), smooth(y, 3)
            fit = fit_motion(t, x, y) or fit
            warnings.append(
                "Sem escala informada. A escala foi estimada supondo queda livre "
                "com g = %.2f m/s². Marque uma referência real para medir de fato."
                % settings.gravity)
        else:
            warnings.append("Sem escala: os valores estão em pixels, não em metros.")

    unit_len = "m" if scale_kind != "ausente" else "px"
    unit_vel = f"{unit_len}/s"
    unit_acc = f"{unit_len}/s²"

    # --- grandezas derivadas ----------------------------------------------
    vy = numeric_velocity(t, y)
    vx = numeric_velocity(t, x)
    speed = [math.hypot(a, b) for a, b in zip(vx, vy)]
    ay = numeric_velocity(t, vy)

    duration = t[-1] - t[0]
    drop = max(y) - min(y)
    horizontal = abs(x[-1] - x[0])
    v_initial = math.hypot(fit.vx0, fit.vy0)
    v_final_observed = speed[-1] if speed else 0.0
    measured_g = fit.measured_gravity
    g_error = (abs(measured_g - settings.gravity) / settings.gravity * 100.0
               if scale_kind == "informado" else None)

    body = obj.to_body()
    mass, mass_kind = obj.resolved_mass()

    # --- previsao ----------------------------------------------------------
    prediction = _predict(traj, fit, t, x, y, obj, body, settings, unit_len)

    # --- resultado ---------------------------------------------------------
    fall_time_total = prediction.get("total_fall_time")
    v_final_pred = prediction.get("final_velocity")

    summary = [
        _value("Duração analisada", duration, "s", "medido", 3),
        _value("Pontos da trajetória", float(n), "pontos", "medido", 0),
        _value("Queda observada", drop, unit_len, "medido"),
        _value("Deslocamento horizontal", horizontal, unit_len, "medido"),
        _value("Velocidade inicial", v_initial, unit_vel,
               "informado" if obj.initial_velocity is not None else "estimado"),
        _value("Velocidade final observada", v_final_observed, unit_vel, "medido"),
        _value("Aceleração medida", measured_g, unit_acc, "medido"),
    ]
    if fall_time_total is not None:
        summary.append(_value("Tempo total de queda", fall_time_total, "s", "estimado", 3))
    if v_final_pred is not None:
        summary.append(_value("Velocidade ao atingir o solo", v_final_pred, unit_vel, "estimado"))

    physics_block = {
        "gravity_used": _value("Gravidade adotada", settings.gravity, "m/s²", "informado"),
        "measured_gravity": _value("Gravidade medida no vídeo", measured_g, unit_acc, "medido"),
        "gravity_error_percent": None if g_error is None else round(g_error, 1),
        "initial_velocity_x": _value("Velocidade inicial X", fit.vx0, unit_vel, "estimado"),
        "initial_velocity_y": _value("Velocidade inicial Y", fit.vy0, unit_vel, "estimado"),
        "mass": _value("Massa", mass, "kg", mass_kind, 3),
        "frontal_area": _value("Área frontal", body.effective_frontal_area(), "m²", "estimado", 4),
        "drag_coefficient": _value("Coeficiente de arrasto", body.effective_drag_coefficient(),
                                   "", "estimado"),
        "terminal_velocity": _value("Velocidade terminal", terminal_velocity(body, settings.gravity),
                                    "m/s", "estimado"),
        "fit_quality_r2": round(fit.r_squared_y, 4),
        "model": "queda livre com arrasto (experimental)" if prediction.get("drag_used")
                 else "queda livre sem resistência do ar",
    }

    series = _build_series(t, x, y, vx, vy, speed, ay, prediction, unit_len)
    reliability = _reliability(n, duration, phys, scale_kind, fit, g_error, mass, fps, warnings)

    return {
        "ok": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "media": payload.get("media") or {},
        "object": {
            "name": obj.name,
            "shape": obj.shape,
            "material": obj.material,
            "fields": [
                _value("Massa", mass, "kg", mass_kind, 3),
                _value("Largura", obj.width, "m", "informado" if obj.width else "ausente"),
                _value("Altura", obj.height, "m", "informado" if obj.height else "ausente"),
                _value("Profundidade", obj.depth, "m", "informado" if obj.depth else "ausente"),
                _value("Densidade", obj.density, "kg/m³", "informado" if obj.density else "ausente", 1),
                _value("Velocidade inicial", obj.initial_velocity, "m/s",
                       "informado" if obj.initial_velocity is not None else "ausente"),
                _value("Altura inicial", obj.initial_height, "m",
                       "informado" if obj.initial_height else "ausente"),
                _value("Ângulo inicial", obj.initial_angle, "graus",
                       "informado" if obj.initial_angle is not None else "ausente", 1),
            ],
        },
        "input": {
            "n_points": n, "duration": round(duration, 4), "fps": fps,
            "scale_kind": scale_kind,
            "meters_per_pixel": meters_per_pixel,
            "unit": unit_len,
        },
        "summary": summary,
        "physics": physics_block,
        "prediction": prediction,
        "series": series,
        "reliability": reliability,
        "warnings": warnings,
        "disclaimer": ("Todos os valores são ESTIMATIVAS obtidas a partir da mídia. "
                       "Perspectiva, resolução, FPS e erros de marcação afetam o resultado."),
    }


# ---------------------------------------------------------------------------
# Previsao
# ---------------------------------------------------------------------------

def _predict(traj: Trajectory, fit, t, x, y, obj: ObjectProperties,
             body: BodyProperties, settings: AnalysisSettings,
             unit_len: str) -> Dict[str, Any]:
    """Estende a trajetoria a partir do ultimo ponto observado."""
    t_last = t[-1]
    vx_last = fit.vx0
    vy_last = fit.vy0 + fit.acceleration_y * t_last
    x_last = float(np.polyval(fit.fit_x.coefficients, t_last)) if fit.fit_x else x[-1]
    y_last = float(np.polyval(fit.fit_y.coefficients, t_last))

    # Nivel do solo: se o usuario informou a altura inicial, o solo esta
    # `initial_height` abaixo do primeiro ponto (que e a origem, y = 0).
    ground_y: Optional[float] = None
    if obj.initial_height and unit_len == "m":
        ground_y = -abs(obj.initial_height)

    horizon = max(0.4, (t_last - t[0]) * 1.5)
    t_ground = None
    if ground_y is not None:
        t_ground = time_to_reach_y(ground_y, y_last, vy_last, fit.acceleration_y)
        if t_ground:
            horizon = t_ground

    drag_used = False
    drag_model = NoDrag()
    if settings.use_drag:
        area = body.effective_frontal_area()
        if body.mass and area:
            drag_model = QuadraticDrag(mass=body.mass, frontal_area=area,
                                       drag_coefficient=body.effective_drag_coefficient(),
                                       air_density=settings.air_density)
            drag_used = True

    if drag_used:
        states = simulate(MotionState(0.0, x_last, y_last, vx_last, vy_last),
                          t_end=horizon, dt=0.005, g=settings.gravity,
                          drag=drag_model, stop_below_y=ground_y)
    else:
        states = trajectory_points(x_last, y_last, vx_last, vy_last,
                                   t_end=horizon, dt=max(0.01, horizon / 120.0),
                                   g=abs(fit.acceleration_y) or settings.gravity)
        if ground_y is not None:
            states = [s for s in states if s.y >= ground_y] or states

    if not states:
        return {"available": False, "reason": INSUFFICIENT_DATA_MESSAGE}

    pred_t = [t_last + s.t for s in states]
    pred_x = [s.x for s in states]
    pred_y = [s.y for s in states]
    pred_v = [math.hypot(s.vx, s.vy) for s in states]

    total_fall_time = None
    final_velocity = None
    if ground_y is not None:
        total_fall_time = pred_t[-1] - t[0]
        final_velocity = pred_v[-1]
    elif obj.initial_height:
        ff = free_fall(abs(obj.initial_height), abs(obj.initial_velocity or 0.0),
                       settings.gravity)
        total_fall_time = ff.fall_time
        final_velocity = ff.final_velocity

    return {
        "available": True,
        "drag_used": drag_used,
        "points_px": traj.physical_to_pixel(pred_x, pred_y),
        "t": [round(v, 4) for v in pred_t],
        "x": [round(v, 4) for v in pred_x],
        "y": [round(v, 4) for v in pred_y],
        "speed": [round(v, 4) for v in pred_v],
        "total_fall_time": total_fall_time,
        "final_velocity": final_velocity,
        "ground_level": ground_y,
        "note": ("Previsão com resistência do ar (experimental)." if drag_used
                 else "Previsão sem resistência do ar."),
    }


# ---------------------------------------------------------------------------
# Series para graficos
# ---------------------------------------------------------------------------

def _build_series(t, x, y, vx, vy, speed, ay, prediction, unit_len) -> Dict[str, Any]:
    def pairs(a, b):
        return [{"x": round(float(p), 4), "y": round(float(q), 4)} for p, q in zip(a, b)]

    out = {
        "position_time": {
            "title": "Posição × tempo",
            "x_label": "tempo (s)", "y_label": f"altura ({unit_len})",
            "series": [{"name": "Observado", "points": pairs(t, y)}],
        },
        "velocity_time": {
            "title": "Velocidade × tempo",
            "x_label": "tempo (s)", "y_label": f"velocidade ({unit_len}/s)",
            "series": [
                {"name": "Vertical", "points": pairs(t, vy)},
                {"name": "Módulo", "points": pairs(t, speed)},
            ],
        },
        "acceleration_time": {
            "title": "Aceleração × tempo",
            "x_label": "tempo (s)", "y_label": f"aceleração ({unit_len}/s²)",
            "series": [{"name": "Vertical", "points": pairs(t, ay)}],
        },
        "trajectory_xy": {
            "title": "Trajetória X × Y",
            "x_label": f"x ({unit_len})", "y_label": f"y ({unit_len})",
            "series": [{"name": "Observado", "points": pairs(x, y)}],
        },
    }
    if prediction.get("available"):
        out["position_time"]["series"].append(
            {"name": "Previsto", "points": pairs(prediction["t"], prediction["y"]),
             "dashed": True})
        out["velocity_time"]["series"].append(
            {"name": "Previsto", "points": pairs(prediction["t"], prediction["speed"]),
             "dashed": True})
        out["trajectory_xy"]["series"].append(
            {"name": "Previsto", "points": pairs(prediction["x"], prediction["y"]),
             "dashed": True})
    return out


# ---------------------------------------------------------------------------
# Confiabilidade
# ---------------------------------------------------------------------------

def _reliability(n, duration, phys, scale_kind, fit, g_error, mass, fps,
                 warnings) -> Dict[str, Any]:
    checks = []
    score = 0

    if n >= 8:
        checks.append({"label": "Pontos da trajetória", "ok": True,
                       "detail": f"{n} pontos"}); score += 30
    elif n >= 5:
        checks.append({"label": "Pontos da trajetória", "ok": True,
                       "detail": f"{n} pontos (o ideal são 8 ou mais)"}); score += 20
    else:
        checks.append({"label": "Pontos da trajetória", "ok": False,
                       "detail": f"apenas {n} pontos"}); score += 8

    if scale_kind == "informado":
        checks.append({"label": "Escala", "ok": True, "detail": "referência real informada"})
        score += 25
    elif scale_kind == "estimado":
        checks.append({"label": "Escala", "ok": False,
                       "detail": "estimada pela gravidade"}); score += 8
    else:
        checks.append({"label": "Escala", "ok": False, "detail": "ausente"})

    if fps:
        checks.append({"label": "Tempo do vídeo", "ok": True, "detail": f"{fps:.0f} FPS"})
        score += 20
    else:
        checks.append({"label": "Tempo do vídeo", "ok": True,
                       "detail": "intervalo informado manualmente"}); score += 12

    r2 = fit.r_squared_y
    if r2 >= 0.98:
        checks.append({"label": "Ajuste do modelo", "ok": True, "detail": f"R² = {r2:.3f}"})
        score += 15
    elif r2 >= 0.90:
        checks.append({"label": "Ajuste do modelo", "ok": True, "detail": f"R² = {r2:.3f}"})
        score += 9
    else:
        checks.append({"label": "Ajuste do modelo", "ok": False,
                       "detail": f"R² = {r2:.3f}, pontos dispersos"})
        warnings.append("Os pontos não seguem bem uma parábola. Reveja a marcação.")

    if mass:
        checks.append({"label": "Massa do objeto", "ok": True, "detail": "disponível"})
        score += 5

    if g_error is not None:
        ok = g_error <= 15
        checks.append({"label": "Coerência com g", "ok": ok,
                       "detail": f"desvio de {g_error:.1f}%"})
        score += 5 if ok else 0
        if not ok:
            warnings.append(
                "A gravidade medida difere mais de 15%% do valor esperado (%.1f%%). "
                "Verifique a escala, o FPS e a perspectiva da câmera." % g_error)

    score = int(min(100, score))
    if score >= 80:
        label = "Boa"
    elif score >= 55:
        label = "Razoável"
    else:
        label = "Baixa"

    return {"score": score, "label": label, "checks": checks}


# ---------------------------------------------------------------------------
# Caso de dados insuficientes
# ---------------------------------------------------------------------------

def _insufficient(traj: Trajectory, obj: ObjectProperties,
                  settings: AnalysisSettings, reason: str) -> Dict[str, Any]:
    return {
        "ok": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "message": INSUFFICIENT_DATA_MESSAGE,
        "reason": reason,
        "hint": "Tente marcar manualmente mais pontos ao longo do movimento.",
        "input": {"n_points": len(traj), "fps": traj.fps},
        "reliability": {"score": 0, "label": "Insuficiente", "checks": []},
    }
