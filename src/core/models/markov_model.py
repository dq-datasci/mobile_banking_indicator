import numpy as np
import pandas as pd
from src.core.interfaces.stochastic_interface import IStochasticModel
from src.core.security.audit_logger import AuditLogger

ESTADOS = ["Satisfecho", "Neutro", "Queja"]

# Matriz ilustrativa: solo se usa si los datos no alcanzan para estimarla.
MATRIZ_ESCENARIO = {
    "Satisfecho": {"Satisfecho": 0.80, "Neutro": 0.15, "Queja": 0.05},
    "Neutro": {"Satisfecho": 0.20, "Neutro": 0.60, "Queja": 0.20},
    "Queja": {"Satisfecho": 0.05, "Neutro": 0.25, "Queja": 0.70},
}


def estado_desde_rating(rating: pd.Series) -> pd.Series:
    """Misma regla que el NPS: 5 promotor, 3-4 pasivo, 1-2 detractor."""
    return pd.Series(
        np.select(
            [rating == 5, rating.isin([3, 4]), rating.isin([1, 2])],
            ESTADOS,
            default="",
        ),
        index=rating.index,
    )


def vector_estacionario(matriz: dict) -> dict:
    """Resuelve π = πP con Σπ = 1 (cadena ergódica de 3 estados)."""
    p = np.array([[matriz[i][j] for j in ESTADOS] for i in ESTADOS])
    a = np.vstack([p.T - np.eye(len(ESTADOS)), np.ones(len(ESTADOS))])
    b = np.concatenate([np.zeros(len(ESTADOS)), [1.0]])
    pi, *_ = np.linalg.lstsq(a, b, rcond=None)
    return {e: float(round(v, 6)) for e, v in zip(ESTADOS, pi)}


class MarkovModel(IStochasticModel):
    """
    Cadena de Markov de satisfacción: Satisfecho (promotor), Neutro (pasivo), Queja (detractor).

    La matriz se estima con reseñas consecutivas del mismo usuario (user_hash ordenado por fecha).
    Los hashes con demasiadas reseñas (p. ej. el nombre genérico "Un usuario de Google") se excluyen
    porque mezclan personas distintas. Si alguna fila tiene menos de `min_transiciones`, se usa la
    matriz de escenario y se indica en `metodo.fuente`.
    """

    def __init__(self, min_transiciones: int = 30, max_resenas_por_usuario: int = 50):
        self.logger = AuditLogger()
        self.min_transiciones = min_transiciones
        self.max_resenas_por_usuario = max_resenas_por_usuario

    def _distribucion_actual(self, df: pd.DataFrame) -> dict:
        totales = [
            df[c].sum() if c in df.columns else 0
            for c in ("promoters", "passives", "detractors")
        ]
        total = sum(totales)
        if total == 0:
            return {}
        return {e: float(t / total) for e, t in zip(ESTADOS, totales)}

    def _transiciones(self, reviews: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
        r = reviews.dropna(subset=["user_hash", "review_date", "rating"]).copy()
        conteo = r.user_hash.value_counts()
        excluidos = conteo[conteo > self.max_resenas_por_usuario]
        r = r[~r.user_hash.isin(excluidos.index)]
        r["estado"] = estado_desde_rating(r.rating.astype(int))
        r = r[r.estado != ""].sort_values(["user_hash", "review_date", "review_id"])
        r["siguiente"] = r.groupby("user_hash").estado.shift(-1)
        pares = r.dropna(subset=["siguiente"])
        tabla = pd.crosstab(pares.estado, pares.siguiente).reindex(
            index=ESTADOS, columns=ESTADOS, fill_value=0
        )
        info = {
            "usuarios_con_mas_de_una_resena": int(
                r.user_hash.duplicated(keep=False).groupby(r.user_hash).any().sum()
            ),
            "transiciones": int(len(pares)),
            "hashes_excluidos": int(len(excluidos)),
            "resenas_excluidas": int(excluidos.sum()),
        }
        return tabla, info

    def calculate(self, df: pd.DataFrame, reviews: pd.DataFrame | None = None) -> dict:
        self.logger.info("MarkovModel", "Calculating Markov Transition Matrix...")
        try:
            actual = self._distribucion_actual(df)
            if not actual:
                return {}
            matriz, metodo = (
                MATRIZ_ESCENARIO,
                {"fuente": "escenario", "motivo": "sin reseñas individuales"},
            )
            if reviews is not None and len(reviews):
                tabla, info = self._transiciones(reviews)
                por_fila = tabla.sum(axis=1)
                metodo = {
                    **info,
                    "transiciones_por_estado": {e: int(por_fila[e]) for e in ESTADOS},
                }
                if (por_fila >= self.min_transiciones).all():
                    prob = tabla.div(por_fila, axis=0)
                    matriz = {
                        i: {j: float(round(prob.loc[i, j], 4)) for j in ESTADOS}
                        for i in ESTADOS
                    }
                    metodo["fuente"] = "estimada"
                else:
                    metodo["fuente"] = "escenario"
                    metodo["motivo"] = (
                        f"alguna fila tiene menos de {self.min_transiciones} transiciones"
                    )
            return {
                "transition_matrix": matriz,
                "stationary_probabilities": vector_estacionario(matriz),
                "current_distribution": actual,
                "metodo": metodo,
            }
        except Exception as e:
            self.logger.error("MarkovModel", f"Error in calculation: {str(e)}")
            return {}
