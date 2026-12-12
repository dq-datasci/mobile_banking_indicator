"""Exporta la capa gold a CSV en esquema estrella para Power BI.

Uso: uv run --with deltalake --with pandas --with pyarrow python scripts/export_powerbi.py
Salida: powerbi/data/{fact_reviews,dim_app,dim_date}.csv

No exporta user_hash ni el texto de las reseñas: el tablero solo necesita métricas.
"""

from pathlib import Path

import pandas as pd
from deltalake import DeltaTable

GOLD = Path("data/gold")
OUT = Path("powerbi/data")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fact = DeltaTable(GOLD / "Fact_Reviews").to_pandas()
    dim_app = DeltaTable(GOLD / "Dim_App").to_pandas()
    dim_app = dim_app[dim_app["is_current"]][
        ["app_sk", "app_id", "app_name", "bank_name"]
    ]
    for col in ("app_name", "bank_name"):
        dim_app[col] = dim_app[col].str.replace("_", " ")

    fecha = pd.to_datetime(fact["review_date"], utc=True)
    fact = pd.DataFrame(
        {
            "review_id": fact["review_id"],
            "app_sk": fact["app_sk"],
            "date_key": fecha.dt.strftime("%Y%m%d").astype(int),
            "rating": fact["rating"],
            # Misma regla que src/core/models/nps_calculator.py: 5 promotor, 3-4 pasivo, 1-2 detractor.
            "nps_group": pd.cut(
                fact["rating"], [0, 2, 4, 5], labels=["Detractor", "Pasivo", "Promotor"]
            ),
            "is_churn_risk": fact["is_churn_risk"],
            "has_bank_reply": fact["has_bank_reply"],
            "content_length": fact["content_length"],
            "hour_of_day": fact["hour_of_day"],
            "app_version": fact["appVersion"],
        }
    )
    dias = pd.date_range(
        fecha.min().normalize(), fecha.max().normalize(), freq="D"
    ).tz_localize(None)
    dim_date = pd.DataFrame(
        {
            "date_key": dias.strftime("%Y%m%d").astype(int),
            "date": dias.date,
            "year": dias.year,
            "quarter": dias.quarter,
            "month": dias.month,
            "year_month": dias.strftime("%Y-%m"),
        }
    )
    fact.to_csv(OUT / "fact_reviews.csv", index=False)
    dim_app.to_csv(OUT / "dim_app.csv", index=False)
    dim_date.to_csv(OUT / "dim_date.csv", index=False)
    print(
        f"fact_reviews: {len(fact):,} filas · dim_app: {len(dim_app)} · dim_date: {len(dim_date):,}"
    )


if __name__ == "__main__":
    main()
