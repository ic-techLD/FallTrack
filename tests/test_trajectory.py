"""Testes da conversao pixel <-> metro."""

import pytest

from backend.trajectory.trajectory import (Scale, TrackPoint, Trajectory,
                                           points_from_frames)


def test_escala_converte_pixels_em_metros():
    s = Scale(reference_pixels=200.0, reference_meters=2.0)
    assert s.meters_per_pixel == pytest.approx(0.01)


def test_eixo_y_e_invertido_na_conversao():
    # o objeto desce na imagem (y cresce), logo deve descer na fisica (y < 0)
    t = Trajectory(points=[TrackPoint(100, 100, 0.0), TrackPoint(100, 300, 1.0)],
                   scale=Scale(100.0, 1.0))
    p = t.to_physical()
    assert p.y[0] == pytest.approx(0.0)
    assert p.y[1] == pytest.approx(-2.0)


def test_volta_para_pixels_e_simetrica():
    t = Trajectory(points=[TrackPoint(50, 50, 0.0), TrackPoint(50, 150, 1.0)],
                   scale=Scale(100.0, 1.0))
    p = t.to_physical()
    de_volta = t.physical_to_pixel(p.x, p.y)
    assert de_volta[1]["y"] == pytest.approx(150.0)


def test_sem_escala_os_valores_ficam_em_pixels():
    t = Trajectory(points=[TrackPoint(0, 0, 0.0), TrackPoint(0, 10, 1.0)])
    p = t.to_physical()
    assert p.unit == "px" and p.has_scale is False


def test_tempo_calculado_pelo_fps():
    pts = points_from_frames([{"x": 0, "y": 0, "frame": 0},
                              {"x": 1, "y": 5, "frame": 30}], fps=30.0)
    assert pts[1].t == pytest.approx(1.0)


def test_pontos_sao_ordenados_pelo_tempo():
    t = Trajectory()
    t.add(TrackPoint(0, 0, 2.0))
    t.add(TrackPoint(0, 0, 1.0))
    assert [p.t for p in t.points] == [1.0, 2.0]
