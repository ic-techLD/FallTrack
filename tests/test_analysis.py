"""Teste de ponta a ponta do modulo de calculo, com uma queda simulada.

Geramos pontos sinteticos de uma queda livre real, convertemos para pixels e
verificamos se a analise consegue recuperar a gravidade original. E o teste
mais importante do projeto: se ele passa, a cadeia
    pixels -> metros -> ajuste -> fisica
esta correta.
"""

import math

import pytest

from backend.calculations.analysis import analyze

FPS = 60.0
MPP = 0.01          # 1 pixel = 1 cm
G = 9.81


def queda_sintetica(n=20, y0_px=50.0, x0_px=100.0, vx=0.5):
    pontos = []
    for i in range(n):
        t = i / FPS
        queda_m = 0.5 * G * t * t
        pontos.append({"x": x0_px + (vx * t) / MPP,
                       "y": y0_px + queda_m / MPP,
                       "frame": i, "source": "auto"})
    return pontos


def test_analise_recupera_a_gravidade():
    r = analyze({
        "points": queda_sintetica(),
        "scale": {"reference_pixels": 100.0, "reference_meters": 1.0},
        "fps": FPS,
        "object": {"name": "esfera", "mass": 0.2, "shape": "esfera",
                   "width": 0.05, "initial_height": 2.0},
        "settings": {"gravity": G, "smooth_points": False},
    })
    assert r["ok"] is True
    assert r["physics"]["measured_gravity"]["value"] == pytest.approx(G, rel=0.02)
    assert r["physics"]["gravity_error_percent"] < 5
    assert r["reliability"]["label"] == "Boa"


def test_previsao_existe_e_alcanca_o_solo():
    r = analyze({
        "points": queda_sintetica(),
        "scale": {"reference_pixels": 100.0, "reference_meters": 1.0},
        "fps": FPS,
        "object": {"initial_height": 2.0},
    })
    p = r["prediction"]
    assert p["available"] is True
    assert p["total_fall_time"] == pytest.approx(math.sqrt(2 * 2.0 / G), rel=0.1)
    assert len(p["points_px"]) > 5


def test_poucos_pontos_dao_mensagem_clara():
    r = analyze({"points": [{"x": 0, "y": 0, "frame": 0},
                            {"x": 0, "y": 10, "frame": 1}], "fps": 30})
    assert r["ok"] is False
    assert "dados suficientes" in r["message"]


def test_sem_escala_a_calibracao_por_gravidade_entra():
    r = analyze({"points": queda_sintetica(), "fps": FPS,
                 "settings": {"calibrate_scale_by_gravity": True}})
    assert r["ok"] is True
    assert r["input"]["scale_kind"] == "estimado"
    # a escala recuperada deve bater com a real (1 cm por pixel)
    assert r["input"]["meters_per_pixel"] == pytest.approx(MPP, rel=0.05)
    assert any("escala foi estimada" in w for w in r["warnings"])


def test_series_dos_graficos_sao_geradas():
    r = analyze({"points": queda_sintetica(), "fps": FPS,
                 "scale": {"reference_pixels": 100.0, "reference_meters": 1.0}})
    for chave in ("position_time", "velocity_time", "acceleration_time", "trajectory_xy"):
        assert chave in r["series"]
        assert r["series"][chave]["series"][0]["points"]
