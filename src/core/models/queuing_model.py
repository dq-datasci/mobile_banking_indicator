import pandas as pd
from src.core.interfaces.stochastic_interface import IStochasticModel
from src.core.security.audit_logger import AuditLogger


class QueuingModel(IStochasticModel):
    """
    Teoría de colas M/M/1 para la atención de quejas.

    λ (llegadas/hora): reseñas de queja (rating 1-2) de los últimos `ventana_dias` días con datos,
    contados hasta la reseña más reciente. μ (respuestas/hora) es un parámetro de capacidad: los
    datos no dicen cuándo respondió el banco, solo si respondió. Si ρ = λ/μ ≥ 1 la cola es inestable
    y se informa así (W y Lq no existen), en vez de ajustar μ.
    """

    def __init__(self, mu_respuestas_por_hora: float = 2.0, ventana_dias: int = 30):
        self.logger = AuditLogger()
        self.mu = mu_respuestas_por_hora
        self.ventana_dias = ventana_dias

    def calculate(self, df: pd.DataFrame, reviews: pd.DataFrame | None = None) -> dict:
        self.logger.info(
            "QueuingModel", "Calculating Queuing Theory metrics (M/M/1)..."
        )
        try:
            horas = self.ventana_dias * 24.0
            contexto: dict = {
                "ventana_dias": self.ventana_dias,
                "mu_es_parametro": True,
            }
            if reviews is not None and len(reviews):
                fechas = pd.to_datetime(reviews.review_date, utc=True)
                fin = fechas.max()
                inicio = fin - pd.Timedelta(days=self.ventana_dias)
                en_ventana = reviews[fechas > inicio]
                quejas = en_ventana[en_ventana.rating <= 2]
                lambda_rate = len(quejas) / horas
                contexto.update(
                    {
                        "lambda_fuente": "quejas (rating 1-2) en la ventana",
                        "ventana_inicio": inicio.isoformat(),
                        "ventana_fin": fin.isoformat(),
                        "quejas_en_ventana": int(len(quejas)),
                        "proporcion_quejas_respondidas": (
                            float(round(quejas.has_bank_reply.mean(), 4))
                            if len(quejas) and "has_bank_reply" in quejas
                            else None
                        ),
                    }
                )
            else:
                total = df["detractors"].sum() if "detractors" in df.columns else 0
                lambda_rate = total / horas
                contexto["lambda_fuente"] = (
                    "supuesto: todos los detractores en la ventana (sin fechas)"
                )

            mu_rate = self.mu
            rho = lambda_rate / mu_rate if mu_rate > 0 else float("inf")
            estable = rho < 1
            return {
                "lambda_arrivals_per_hour": round(lambda_rate, 4),
                "mu_service_per_hour": round(mu_rate, 4),
                "rho_saturation_prob": round(rho, 4),
                "saturado": not estable,
                "w_expected_wait_hours": round(1 / (mu_rate - lambda_rate), 4)
                if estable
                else None,
                "lq_queue_length": round(rho**2 / (1 - rho), 4) if estable else None,
                "contexto": contexto,
            }
        except Exception as e:
            self.logger.error("QueuingModel", f"Error in calculation: {str(e)}")
            return {}
