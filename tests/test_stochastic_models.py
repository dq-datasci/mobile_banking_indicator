import json

import numpy as np
import pandas as pd

from src.core.models.markov_model import ESTADOS, MarkovModel, vector_estacionario
from src.core.models.queuing_model import QueuingModel

AGGR = pd.DataFrame(
    {"promoters": [60], "passives": [10], "detractors": [30], "total_reviews": [100]}
)


def _resenas(secuencias: dict, inicio="2026-01-01") -> pd.DataFrame:
    filas, n = [], 0
    for usuario, ratings in secuencias.items():
        for k, r in enumerate(ratings):
            filas.append(
                {
                    "review_id": f"r{n}",
                    "user_hash": usuario,
                    "review_date": pd.Timestamp(inicio, tz="UTC")
                    + pd.Timedelta(days=k),
                    "rating": r,
                    "has_bank_reply": k % 2 == 0,
                }
            )
            n += 1
    return pd.DataFrame(filas)


def test_estacionario_cumple_pi_p_igual_pi():
    m = {
        "Satisfecho": {"Satisfecho": 0.9, "Neutro": 0.05, "Queja": 0.05},
        "Neutro": {"Satisfecho": 0.3, "Neutro": 0.4, "Queja": 0.3},
        "Queja": {"Satisfecho": 0.2, "Neutro": 0.1, "Queja": 0.7},
    }
    pi = vector_estacionario(m)
    p = np.array([[m[i][j] for j in ESTADOS] for i in ESTADOS])
    v = np.array([pi[e] for e in ESTADOS])
    assert np.allclose(v @ p, v, atol=1e-5) and abs(v.sum() - 1) < 1e-5


def test_matriz_estimada_con_transiciones_reales():
    # 40 usuarios 5→1, 40 usuarios 1→3, 40 usuarios 4→5: cada fila tiene 40 transiciones.
    sec = (
        {f"a{i}": [5, 1] for i in range(40)}
        | {f"b{i}": [1, 3] for i in range(40)}
        | {f"c{i}": [4, 5] for i in range(40)}
    )
    out = MarkovModel(min_transiciones=30).calculate(AGGR, _resenas(sec))
    assert out["metodo"]["fuente"] == "estimada"
    assert out["transition_matrix"]["Satisfecho"]["Queja"] == 1.0
    assert out["transition_matrix"]["Queja"]["Neutro"] == 1.0
    assert out["transition_matrix"]["Neutro"]["Satisfecho"] == 1.0
    assert out["current_distribution"] == {
        "Satisfecho": 0.6,
        "Neutro": 0.1,
        "Queja": 0.3,
    }
    assert out["metodo"]["transiciones"] == 120


def test_hash_generico_excluido_y_escenario_si_no_alcanza():
    sec = {"generico": [5, 1] * 100, "u1": [5, 4]}
    out = MarkovModel(min_transiciones=30, max_resenas_por_usuario=50).calculate(
        AGGR, _resenas(sec)
    )
    assert (
        out["metodo"]["hashes_excluidos"] == 1
        and out["metodo"]["resenas_excluidas"] == 200
    )
    assert out["metodo"]["transiciones"] == 1
    assert out["metodo"]["fuente"] == "escenario"
    json.dumps(out)  # serializable


def test_cola_saturada_se_informa_sin_ajustar_mu():
    # 2000 quejas en los últimos 30 días → λ ≈ 2,78/h > μ = 2.
    r = _resenas({f"u{i}": [1] for i in range(2000)})
    r["review_date"] = pd.Timestamp("2026-06-01", tz="UTC") - pd.to_timedelta(
        np.arange(2000) % 29, unit="D"
    )
    out = QueuingModel(mu_respuestas_por_hora=2.0).calculate(AGGR, r)
    assert out["mu_service_per_hour"] == 2.0
    assert out["saturado"] and out["rho_saturation_prob"] > 1
    assert out["w_expected_wait_hours"] is None and out["lq_queue_length"] is None
    assert out["contexto"]["quejas_en_ventana"] == 2000
    json.dumps(out)


def test_cola_estable_solo_cuenta_ventana_y_quejas():
    r = _resenas(
        {f"u{i}": [1] for i in range(100)} | {f"p{i}": [5] for i in range(100)}
    )
    r.loc[:49, "review_date"] = pd.Timestamp(
        "2025-01-01", tz="UTC"
    )  # fuera de la ventana
    out = QueuingModel().calculate(AGGR, r)
    assert out["contexto"]["quejas_en_ventana"] == 50
    assert out["lambda_arrivals_per_hour"] == round(50 / 720, 4)
    assert not out["saturado"] and out["w_expected_wait_hours"] > 0
