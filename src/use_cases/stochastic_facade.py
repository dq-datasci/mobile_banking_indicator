import json
import os
from pathlib import Path
from pyspark.sql import SparkSession
from src.core.models.markov_model import MarkovModel
from src.core.models.queuing_model import QueuingModel
from src.core.security.audit_logger import AuditLogger


class StochasticFacade:
    def __init__(self):
        self.logger = AuditLogger()
        self.markov = MarkovModel()
        self.queuing = QueuingModel()
        self.results_dir = Path("docs/MODELS_RESULTS")

    def _cargar_resenas(self, spark):
        """Reseñas individuales sin texto: hash de usuario, fecha, rating, respuesta y banco."""
        fact_path, dim_path = "data/gold/Fact_Reviews", "data/gold/Dim_App"
        if not (os.path.exists(fact_path) and os.path.exists(dim_path)):
            self.logger.info(
                "StochasticFacade", "Sin Fact_Reviews: Markov y colas usan supuestos."
            )
            return None
        fact = spark.read.format("delta").load(fact_path)
        dim = (
            spark.read.format("delta")
            .load(dim_path)
            .select("app_sk", "bank_name")
            .distinct()
        )  # todas las versiones SCD2: cada app_sk conserva su banco
        return (
            fact.join(dim, "app_sk", "inner")
            .select(
                "review_id",
                "user_hash",
                "review_date",
                "rating",
                "has_bank_reply",
                "bank_name",
            )
            .toPandas()
        )

    def run_all(self):
        self.logger.info("StochasticFacade", "Starting stochastic model execution...")

        try:
            spark = SparkSession.builder.getOrCreate()
            gold_path = "data/gold/Aggr_NPS"

            if not os.path.exists(gold_path):
                self.logger.error("StochasticFacade", "Gold layer not found.")
                return False

            df = spark.read.format("delta").load(gold_path).toPandas()
            reviews = self._cargar_resenas(spark)

            final_results = {}

            # Global
            final_results["Todos los Bancos"] = {
                "markov_chains": self.markov.calculate(df, reviews),
                "queuing_theory": self.queuing.calculate(df, reviews),
            }

            # Por Banco
            if "bank_name" in df.columns:
                for bank in df["bank_name"].unique():
                    df_bank = df[df["bank_name"] == bank]
                    rev_bank = (
                        reviews[reviews["bank_name"] == bank]
                        if reviews is not None
                        else None
                    )
                    final_results[bank] = {
                        "markov_chains": self.markov.calculate(df_bank, rev_bank),
                        "queuing_theory": self.queuing.calculate(df_bank, rev_bank),
                    }

            self.results_dir.mkdir(parents=True, exist_ok=True)
            with open(self.results_dir / "stochastic_results.json", "w") as f:
                json.dump(final_results, f, indent=4, ensure_ascii=False)
                f.write("\n")

            self.logger.info(
                "StochasticFacade",
                "Results saved to stochastic_results.json successfully.",
            )
            return True

        except Exception as e:
            self.logger.error("StochasticFacade", f"Pipeline failed: {str(e)}")
            return False
