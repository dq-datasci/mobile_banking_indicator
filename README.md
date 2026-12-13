# OmniVoC — Voice of Customer analytics for Bolivian mobile banking

> **EN —** OmniVoC turns public app-store reviews into customer-experience KPIs. It scrapes
> ~60k reviews of 8 Bolivian banks' mobile and wallet apps, cleans them in a medallion lakehouse
> (PySpark + Delta Lake, DuckDB), and models loyalty (NPS), churn risk (logit, ROC-AUC 0.79),
> customer-state transitions (Markov chains) and support load (queuing theory), with results
> delivered as Quarto reports and a Streamlit dashboard. Started as my undergraduate thesis
> (synthetic indicator of perceived mobile-banking quality, 2023–2026) and designed to be
> industry-agnostic.

**ES —** OmniVoC convierte las reseñas públicas de las tiendas de aplicaciones en indicadores de
experiencia del cliente. Nació como mi tesis de grado (indicador sintético de la calidad percibida
de la banca móvil en Bolivia) y está pensado para aplicarse a cualquier industria.

---

## Hallazgos principales

Sobre **59 795 reseñas** de Play Store de 8 bancos bolivianos (apps de banca y billeteras):

| Hallazgo | Evidencia |
|---|---|
| Las opiniones están **polarizadas**: casi todo es 1 o 5 estrellas | Media 3,08 y desviación estándar 1,85 en una escala de 1 a 5 |
| Solo el **31,5 %** de las reseñas recibe respuesta del banco | 68,5 % de `replyContent` vacío |
| Responder **reduce** la probabilidad de una reseña de riesgo (≤ 2★) | Logit: `has_bank_reply` con coeficiente −0,12 (p < 0,001) |
| Cuanto más larga la reseña, mayor el riesgo | `content_length` es el predictor más fuerte (z = 70) |
| Brecha de lealtad de **100 puntos** entre bancos | NPS aproximado por estrellas: de +55,6 a −44,2 |

Modelo de riesgo de abandono: logit con 47 836 observaciones, **ROC-AUC 0,79**; comparado con un
baseline AutoML con scikit-learn y MLflow (10 modelos con validación cruzada; el mejor,
Gradient Boosting, AUC 0,78).

![Distribución de calificaciones](docs/EDA_RESULTS/GLOBAL/dist_rating.png)

Informes completos (Quarto): [`docs/MODELS_RESULTS/`](docs/MODELS_RESULTS/) ·
conclusiones del EDA: [`docs/EDA_RESULTS/EDA_CONCLUSIONS.md`](docs/EDA_RESULTS/EDA_CONCLUSIONS.md)

---

## Arquitectura

```text
Play Store / App Store ──► Bronze (crudo) ──► Silver (limpio, anonimizado) ──► Gold (modelo en estrella)
     scrapers (Factory)        PySpark + Delta Lake · DuckDB (Singleton)              │
                                                                                      ▼
                         NPS · Logit de churn · Markov · Colas · AutoML · agente LangGraph
                                                                                      │
                                                             Quarto (PDF) · Streamlit dashboard
```

El código sigue una **arquitectura por capas** (estilo Clean Architecture):

| Capa | Contenido |
|---|---|
| `src/core/` | Interfaces, contratos de datos, modelos (NPS, logit, Markov, colas), seguridad (anonimizador, audit log, incidentes) |
| `src/use_cases/` | Fachadas de NLP, AutoML y modelos estocásticos; agente LangGraph |
| `src/infrastructure/` | Scrapers (Play Store, App Store) con Factory, DuckDB como Singleton, pipelines Silver y Gold |
| `src/presentation/` | Dashboard en Streamlit |
| `src/orchestration/` | Extracción masiva y menú CLI |

**Privacidad:** los datos (`data/`) no se versionan, y los nombres de quienes escriben las reseñas
se seudonimizan con SHA-256 en el momento de la extracción (scraper y validador del contrato
Pydantic), antes de llegar al lakehouse.

## Stack

Python 3.11 · PySpark 3.5 + Delta Lake · DuckDB · ydata-profiling · statsmodels · scikit-learn ·
MLflow · LangGraph · Streamlit · Quarto · `google-play-scraper`

**Calidad:** CI en GitHub Actions con pre-commit (ruff), pytest, bandit, pip-audit y gitleaks ·
GitFlow con PRs · ADRs y estándares de ingeniería en [`docs/`](docs/).

## Cómo ejecutarlo

```bash
micromamba create -f environment.yml
micromamba activate omnivoc_env

python main.py run-all         # Silver → Gold → NPS/Logit → Markov/Colas → AutoML
python main.py run-dashboard   # dashboard en http://localhost:8501
```

Si ya tenías el entorno anterior (Python 3.10), recréalo: `micromamba env remove -n omnivoc_env` y
vuelve a crearlo. Los experimentos de MLflow quedan en `mlflow.db`; puedes verlos con
`mlflow ui --backend-store-uri sqlite:///mlflow.db`.

## Demo pública (Streamlit Community Cloud)

`demo/streamlit_app.py` corre el mismo dashboard en **modo demo**:

- Lee agregados por banco de `demo/data/`, sin el texto de las reseñas ni identificadores de usuario.
- No necesita Spark.
- Instala solo `demo/requirements.txt`.
- Las pestañas que necesitan el modelo entrenado o un LLM explican cómo correrlas en local.
- La pestaña estocástica muestra sus supuestos: la matriz de Markov es ilustrativa y μ es supuesto.

Para publicarla:

1. Entra a <https://share.streamlit.io> con la cuenta de GitHub y autoriza el repositorio.
2. *Create app* → repositorio `dq-datasci/mobile_banking_indicator`, rama `develop`.
3. *Main file path*: `demo/streamlit_app.py` → *Deploy*.

Para probarla en local sin la capa Gold:

```bash
uv venv && uv pip install -r demo/requirements.txt
.venv/bin/streamlit run demo/streamlit_app.py
```

## Estado

Prototipo académico funcional (desarrollo intensivo en junio de 2026). Siguientes pasos
documentados en [`docs/BUSINESS_PRODUCT/DEFERRED_FEATURES.md`](docs/BUSINESS_PRODUCT/DEFERRED_FEATURES.md).
El manual interno del equipo (GitFlow y trabajo con agentes de IA) está en
[`docs/GUIDES/MANUAL_DE_TRABAJO.md`](docs/GUIDES/MANUAL_DE_TRABAJO.md).

## Autor

**David Quintela**: ingeniería de datos, modelado y producto ·
[GitHub](https://github.com/dq-datasci) · [LinkedIn](https://www.linkedin.com/in/david-andres-quintela-saavedra-634977323)

> Los datos provienen de reseñas públicas. Este proyecto no está afiliado a ninguna de las
> entidades analizadas; los indicadores son aproximaciones a partir de calificaciones, no
> encuestas oficiales.

## Licencia

El código está bajo licencia [MIT](LICENSE). No cubre los materiales de terceros de
`docs/CONTEXT/` (lecturas y notebooks de referencia), que pertenecen a sus autores.
