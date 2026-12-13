"""Testes do modulo de fisica. Rodam sem interface, sem OpenCV e sem servidor."""

import math

import pytest

from backend.physics.constants import G_EARTH
from backend.physics.models import (BodyProperties, MotionState, NoDrag,
                                    QuadraticDrag, free_fall, launch_components,
                                    position_at, simulate, terminal_velocity,
                                    time_to_reach_y, trajectory_points,
                                    velocity_at, velocity_from_displacement)


def test_queda_de_20m_sem_velocidade_inicial():
    # t = sqrt(2h/g) = sqrt(40/9.81) = 2.0197 s
    r = free_fall(20.0)
    assert r.fall_time == pytest.approx(math.sqrt(2 * 20 / G_EARTH), rel=1e-9)
    assert r.final_velocity == pytest.approx(G_EARTH * r.fall_time, rel=1e-9)


def test_queda_com_velocidade_inicial_reduz_o_tempo():
    assert free_fall(20.0, v0=5.0).fall_time < free_fall(20.0).fall_time


def test_altura_zero_da_tempo_zero():
    assert free_fall(0.0).fall_time == pytest.approx(0.0)


def test_altura_negativa_e_rejeitada():
    with pytest.raises(ValueError):
        free_fall(-3.0)


def test_torricelli_bate_com_a_cinematica():
    r = free_fall(45.0)
    v = velocity_from_displacement(0.0, G_EARTH, 45.0)
    assert v == pytest.approx(r.final_velocity, rel=1e-9)


def test_posicao_e_velocidade_no_muv():
    assert position_at(2.0, y0=0, v0=0, a=-G_EARTH) == pytest.approx(-2 * G_EARTH)
    assert velocity_at(3.0, v0=1.0, a=-2.0) == pytest.approx(-5.0)


def test_tempo_para_atingir_o_solo():
    t = time_to_reach_y(-10.0, y0=0.0, v0=0.0, a=-G_EARTH)
    assert t == pytest.approx(math.sqrt(20 / G_EARTH), rel=1e-9)


def test_alvo_inalcancavel_retorna_none():
    # subindo, aceleracao para cima: nunca chega em y = -5
    assert time_to_reach_y(-5.0, y0=0.0, v0=1.0, a=+2.0) is None


def test_lancamento_obliquo_tem_alcance_esperado():
    v0, ang = 20.0, 45.0
    vx, vy = launch_components(v0, ang)
    t_voo = 2 * vy / G_EARTH
    pts = trajectory_points(0, 0, vx, vy, t_end=t_voo, dt=t_voo / 200)
    alcance_teorico = v0 ** 2 * math.sin(math.radians(2 * ang)) / G_EARTH
    assert pts[-1].x == pytest.approx(alcance_teorico, rel=1e-3)
    assert pts[-1].y == pytest.approx(0.0, abs=0.05)


def test_rk4_sem_arrasto_reproduz_a_solucao_analitica():
    s0 = MotionState(0, 0, 0, 3.0, 0.0)
    sim = simulate(s0, t_end=1.0, dt=0.001, drag=NoDrag())
    assert sim[-1].y == pytest.approx(-0.5 * G_EARTH, rel=1e-6)
    assert sim[-1].x == pytest.approx(3.0, rel=1e-9)


def test_arrasto_reduz_a_queda():
    s0 = MotionState(0, 0, 0, 0.0, 0.0)
    livre = simulate(s0, t_end=3.0, dt=0.002, drag=NoDrag())
    com_ar = simulate(s0, t_end=3.0, dt=0.002,
                      drag=QuadraticDrag(mass=0.05, frontal_area=0.03,
                                         drag_coefficient=0.47))
    assert com_ar[-1].y > livre[-1].y  # caiu menos


def test_velocidade_terminal_precisa_de_massa_e_area():
    assert terminal_velocity(BodyProperties(shape="esfera")) is None
    vt = terminal_velocity(BodyProperties(mass=0.145, width=0.073, shape="esfera"))
    assert 25 < vt < 45  # bola de beisebol: ~35 m/s
