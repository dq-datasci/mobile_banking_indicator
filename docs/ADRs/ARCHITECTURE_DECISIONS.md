# Registro de Decisiones Arquitectónicas (ADR)

Este documento registra todas las decisiones tecnológicas y de diseño importantes tomadas a lo largo del proyecto, justificando el *por qué* se eligió una opción sobre las alternativas.

## ADR 001: ELT vs ETL en el Pipeline de Datos
*   **Decisión:** Se utilizará un enfoque **ELT (Extract, Load, Transform)** estructurado en Arquitectura Medallón (Bronze, Silver, Gold), en lugar del tradicional ETL.
*   **Alternativa Rechazada:** ETL clásico (extraer, transformar en memoria y guardar solo el resultado limpio).
*   **Justificación:** Extraeremos las reseñas crudas de la Play Store/App Store y las cargaremos (*Load*) inmediatamente en una capa "Bronze" (usando DuckDB/Parquet local). Las transformaciones (limpieza de texto, modelos NLP) se harán después leyendo esa capa Bronze. Elegimos esto porque las APIs de las tiendas tienen límites de peticiones (*rate-limits*). Si nuestro modelo NLP se equivoca o queremos cambiar las reglas de limpieza, con ELT simplemente reprocesamos los datos crudos almacenados, sin tener que volver a extraer todo de internet.

## ADR 002: Orquestación mediante Menú CLI (Capa 4)
*   **Decisión:** Se utilizará un menú interactivo en consola construido con `rich` para orquestar los procesos.
*   **Alternativa Rechazada:** Ejecutar scripts sueltos (ej. `python extract.py`) o usar orquestadores pesados como Airflow localmente.
*   **Justificación:** Un menú CLI cumple con el requisito estricto de tener una "Capa 4 de Orquestación" clara y encapsulada. Permite a los desarrolladores correr el pipeline completo o por partes sin memorizar comandos, aplicando el patrón *Coordinator*.

## ADR 003: Uso de Streamlit para el Dashboard (Business Intelligence)
*   **Decisión:** Streamlit para la capa de presentación final.
*   **Alternativa Rechazada:** Shiny, Plotly Dash, React/Next.js.
*   **Justificación:** Streamlit ofrece el "Fastest Path to a Live App". Al estar en Python puro, se integra nativamente con nuestros modelos de Machine Learning (NLP) y los gráficos de Plotly sin la sobrecarga de mantener un backend/frontend separado.

## ADR 004: Entorno Híbrido con Micromamba y Quarto
*   **Decisión:** Gestión de dependencias con Micromamba soportando R y Python.
*   **Alternativa Rechazada:** Pip/Venv nativo de Python.
*   **Justificación:** El proyecto requiere modelos de Econometría II (usualmente mejores en R o requieren librerías estadísticas pesadas) e IA/NLP (exclusivo de Python). Micromamba permite aislar ambos lenguajes en un solo entorno de forma extremadamente rápida. Quarto nos permite crear reportes que ejecuten celdas de ambos lenguajes.

## ADR 005: Patrón Strategy y Data Contracts
*   **Decisión:** Implementar Data Contracts entre capas y el patrón Strategy para los extractores.
*   **Justificación:** Cumplimiento de Principios SOLID. Si mañana se quiere agregar una nueva fuente (ej. reseñas de Facebook), solo se añade una nueva *Strategy* sin tocar la orquestación. Los *Data Contracts* aseguran que ninguna basura de la red ensucie la base de datos de análisis.

## ADR 006: Monolito Modular vs Microservicios
*   **Decisión:** El proyecto se construirá como un **Monolito Modular** (todo el código en un solo repositorio estructurado por carpetas).
*   **Alternativa Rechazada:** Microservicios, Kubernetes.
*   **Justificación:** Para un proyecto de Ciencia de Datos / BI, usar Microservicios y Kubernetes es una sobreingeniería masiva (overkill) que solo añadiría latencia de red y costos de servidor. Al usar un Monolito "Modular" (gracias a nuestras capas `src/core`, `src/use_cases`), mantenemos la simplicidad de un solo código base, pero con la limpieza y desacoplamiento como si fueran microservicios.

## ADR 007: Docker y Estrategia de Despliegue (Web vs Desktop/Mobile)
*   **Decisión:** El producto final se "dockerizará" (Docker) para ser desplegado en la **Web** (Nube).
*   **Alternativas Rechazadas:** App para celular, App de Escritorio nativa.
*   **Justificación:** El objetivo final es un Dashboard Analítico (Indicador Sintético). Visualizar gráficos econométricos complejos y tablas PySpark en la pantalla de un celular brinda una pésima experiencia de usuario. Empaquetarlo como app de escritorio es limitante. Usaremos **Docker** para encapsular nuestro entorno y desplegaremos la aplicación web en la nube (ej. Streamlit Cloud o AWS) para que cualquier profesor o jurado pueda interactuar con el proyecto simplemente usando un link en su navegador.

## ADR 008: Arquitectura de Agentes IA (LangChain y LangGraph)
*   **Decisión:** Mantendremos LangChain y LangGraph como el cerebro lógico para el procesamiento avanzado y agentes RAG.
*   **Justificación:** El RAG nos permitirá "chatear con las quejas de los usuarios". LangGraph nos permite construir agentes con estado persistente. Para este proyecto, el módulo LangChain servirá de soporte para el análisis NLP complejo y la interrogación de los contratos de datos.

## ADR 009: Principios UX/UI del Dashboard (Patrón F y Storytelling)
*   **Decisión:** El Dashboard se diseñará usando el **Patrón F**, Jerarquía Visual estricta, un *Grid System* y la técnica de *Storytelling*.
*   **Alternativas Rechazadas:** Dashboard de "tablero caótico" sin flujo de lectura (ej. Z-Pattern).
*   **Justificación:** Los ejecutivos no leen, escanean. El **Patrón F** dicta que lo más crítico va arriba a la izquierda y el contenido fluye hacia abajo. Usaremos **Storytelling** para responder en secuencia: ¿Qué pasó? (Métricas generales), ¿Por qué pasó? (Modelos NLP causales), ¿Qué debemos hacer? (Árboles de Decisión y Optimización).

## ADR 010: Patrón Singleton para Base de Datos y Pydantic Data Contracts
*   **Decisión:** Se utilizará el patrón Singleton para mantener una única conexión global a DuckDB y `pydantic` para validar estrictamente los datos antes de insertarlos.
*   **Justificación:** Instanciar múltiples veces DuckDB genera bloqueos y sobrecarga de memoria. El Singleton asegura eficiencia (SRP). Pydantic garantiza que la "basura" o cambios inesperados en las APIs de scraping no rompan ni corrompan el Data Lakehouse (Bronze Layer).

## ADR 011: Anonimización de PII en la Capa de Ingesta (Privacy by Design)
*   **Decisión:** Se utilizarán validadores integrados (`@field_validator` de Pydantic) en los *Data Contracts* (ej. `PlayStoreReviewContract`) para aplicar hashing SHA-256 de forma inmediata a los datos personales (PII) durante la instanciación.
*   **Alternativas Rechazadas:** Extraer en texto plano hacia la capa Bronze y luego anonimizar usando PySpark/DuckDB antes de pasar a la capa Silver.
*   **Justificación:** Aplicar *Privacy by Design* garantiza que la base de datos local (capa Bronze) nunca almacene texto plano. Esto mitiga radicalmente el riesgo de fuga de datos en entornos de desarrollo local y cumple de manera más estricta con ISO 27001 y PoLP.

## ADR 012: Sustitución de Flake8 y Black por Ruff como Linter/Formatter Principal
*   **Decisión:** Se ha adoptado **Ruff** en el pipeline de CI/CD para reemplazar a Flake8 y Black en las tareas de linting y formateo de código, gestionado a través de hooks de `pre-commit`.
*   **Alternativas Rechazadas:** Mantener Flake8 y Black como herramientas separadas.
*   **Justificación:** Ruff está escrito en Rust y unifica tanto el linting (Flake8) como el formateo (Black) en una única herramienta que es órdenes de magnitud más rápida. Esto reduce la sobrecarga de dependencias, disminuye los tiempos de ejecución de las GitHub Actions y promueve una mejor experiencia de desarrollo (DX) al aplicar reglas de calidad de manera casi instantánea y estricta, lo que facilita el cumplimiento de SRP (identificando dead code e importaciones no usadas).

## ADR 013: Desarrollo Orientado a Datos de Muestra (Sample Data Driven Development)
*   **Decisión:** Durante las fases de construcción del MVP, se utilizarán identificadores de aplicaciones "ligeras" o aleatorias de las tiendas de apps para poblar la capa Bronze y probar los modelos, aplazando la ingesta de los datos masivos del banco real hasta la fase de integración final.
*   **Justificación:** Procesar y aplicar NLP sobre millones de reseñas en cada iteración de desarrollo generaría enormes cuellos de botella por los límites de las APIs (Rate-Limits), latencia y consumo de RAM. Construir las tuberías con una muestra ligera permite alta velocidad de desarrollo, iteraciones rápidas y ahorro computacional. Debido a nuestra arquitectura desacoplada (Strategy/Factory), cambiar a la data masiva real al final será tan simple como reemplazar el parámetro `app_id` en el orquestador.

## ADR 014: Star Schema y SCD Tipo 2 en Capa Gold
*   **Decisión:** Se modelará la capa Gold de datos utilizando un Esquema de Estrella (Fact y Dimensiones) implementando Slowly Changing Dimensions (SCD Tipo 2) para dimensiones históricas críticas.
*   **Alternativas Rechazadas:** Tablones anchos (One-Big-Table) o esquemas puramente normalizados (3NF) para analítica.
*   **Justificación:** Optimiza dramáticamente el rendimiento de consultas agregadas para herramientas de BI (Streamlit) al evitar JOINs en cascada. El uso de SCD Tipo 2 (con claves subrogadas, `valid_from`, `valid_to`, `is_current`) garantiza que las alteraciones en las dimensiones (ej. una app cambiando de categoría) no corrompan ni reescriban la historia analítica del comportamiento de Churn/NPS.

## ADR 015: Adopción del marco ITIL 4 para la Gestión de Servicios (ITSM)
*   **Decisión:** Se adoptará el Sistema de Valor del Servicio (SVS) y los Principios Guía de ITIL 4 para la gestión operativa y de mejora continua.
*   **Justificación:** A medida que los servicios de OmniVoC crecen en complejidad, la agilidad DevOps requiere de prácticas formales como la Gestión de Incidentes, Problemas y Habilitación del Cambio para minimizar riesgos y deuda técnica sin sacrificar la velocidad de entrega al mercado. ITIL 4 provee este enfoque holístico centrado en el valor, evitando el trabajo en silos y protegiendo los entornos de producción.

## ADR 016: Sistema de Logging Centralizado e Inyección de Dependencias
*   **Decisión:** Se implementará un `AuditLogger` centralizado basado en la librería `logging` de Python, inyectado en las clases base (como `BaseScraper`).
*   **Alternativas Rechazadas:** Loggers globales regados por cada archivo, o imprimir a consola con `print`.
*   **Justificación:** Cumplimiento de ISO 27001 (Control A.8.15 y A.8.16). Un logger inyectado en las interfaces abstractas asegura que el código mantenga el Single Responsibility Principle (SRP) de SOLID, a la vez que se audita cada extracción o manipulación de PII en formato estructurado JSON. Esto permite en el futuro conectar un recolector de logs (ej. ELK Stack) para monitorización y soporte de la Mesa de Servicios (ITIL).

## ADR 017: Business Impact Analysis (BIA) e ISO 22301 (SGCN)
*   **Decisión:** Se establecerá formalmente la adopción de un Sistema de Gestión de Continuidad del Negocio (SGCN), incluyendo el cálculo del MTPD (Maximum Tolerable Period of Disruption) a 24 horas para la Capa Silver/Gold.
*   **Alternativas Rechazadas:** No definir SLAs de disponibilidad, operando como un proyecto de investigación informal.
*   **Justificación:** Al ser un SaaS B2B Enterprise, la ISO 22301 nos exige proteger y restaurar actividades críticas ante desastres. Al definir el MTPD explícitamente y bloquear la edición directa de la Capa Bronze desde la API (Principle of Least Privilege), reducimos el riesgo de que una caída o corrupción del modelo paralice la toma de decisiones gerenciales de nuestros clientes.

## ADR 018: Escaneo Automático de Seguridad y Prevención OWASP (Bandit & Gitleaks)
*   **Decisión:** Se integraron `bandit` y `gitleaks` en el pipeline de CI/CD (GitHub Actions) como parte de nuestro DevSecOps y cumplimiento OWASP Top 10 2025.
*   **Justificación:** Automatizar el escaneo de inyecciones de código y exposición de credenciales cumple con los controles ISO 27001 (A.8.29) y fortifica la característica de "Security" de la ISO 25010, permitiendo *shift-left testing* sin interrumpir el flujo del desarrollador.

## ADR 019: MLflow Local vs Databricks MLflow (MVP Constraint)
*   **Decisión:** Mantener el tracking de PyCaret con MLflow en modo local para el MVP y diferir el uso de Databricks MLflow al Release 3.
*   **Justificación:** Conforme al *BUSINESS_MODEL.md*, el costo de desarrollo del MVP debe ser de $0. Configurar un tracking URI apuntando a un workspace local permite la evaluación de métricas de clasificación, matrices de confusión y experimentación ágil sin requerir infraestructura cloud externa ni sacrificar los principios de Trazabilidad MLOps.


### ADR 10: Downgrade PySpark a 3.5.0 para compatibilidad con Delta 3.1.0
*   **Contexto:** Hubo problemas de compatibilidad (`java.lang.NoClassDefFoundError: scala/collection/IterableOnce` y `TimeAdd`) al usar PySpark 3.5.1 de conda-forge (Scala 2.13) con Delta Lake 3.x.
*   **Decisión:** Downgradear PySpark a 3.5.0 en `environment.yml` y alinear la versión de Delta Lake a `delta-spark_2.12:3.1.0`.
*   **Consecuencias:** Se resolvieron los problemas de compatibilidad y los fallos de Scala, permitiendo hidratar las capas Silver y Gold sin cuellos de botella de memoria.

## ADR 020: Extracción Teórica a Markdown y Eliminación de PDFs (DevOps/MLOps)
*   **Contexto:** Los libros de texto de Econometría originales (Gujarati y Stock-Watson) estaban almacenados en el repositorio como PDFs que sumaban más de 14MB, ralentizando los clones y el pipeline CI/CD.
*   **Decisión:** Extraer exclusivamente la base teórica (Logit/Probit y Datos de Panel) requerida para la predicción de Churn y cálculo de NPS a archivos Markdown (`GUJARATI_SUMMARY.md` y `STOCK_WATSON_SUMMARY.md`) y borrar los PDFs.
*   **Consecuencias:** El repositorio se optimiza masivamente, los principios matemáticos quedan como código versionable fácil de consultar, y se reducen los riesgos de la cadena de suministro (OWASP A08).

## ADR 021: AutoML con scikit-learn en lugar de PyCaret (2026-12-13)
*   **Contexto:** PyCaret 3.3.2 (última versión, sin mantenimiento activo) fija, a través de sktime y MLflow 2.11, `scikit-learn<1.5`, `pandas<2.2`, `pyarrow<16`, `protobuf<5` y `gunicorn<22`. Eso impedía cerrar cerca de la mitad de las vulnerabilidades del issue #56. En el proyecto solo se usaban `setup`, `compare_models`, `pull`, `save_model`, `load_model` y `predict_model`.
*   **Decisión:** Reemplazar la fachada `AutoMLFacade` por scikit-learn puro. Compara 10 clasificadores con `predict_proba`, cada uno en un `Pipeline` con `StandardScaler`, usando validación cruzada estratificada de 10 particiones sobre el 70 % de los datos (como PyCaret). Se mantienen las mismas columnas de métricas. El mejor modelo se elige por AUC y se reentrena, y se informa además su desempeño en un holdout del 30 %. Cada candidato se registra como un run de MLflow, y el mejor se guarda con `joblib`.
*   **Consecuencias:**
    *   Las métricas son equivalentes: Gradient Boosting con AUC de validación cruzada de 0,783 (PyCaret daba 0,784) y AUC de holdout de 0,769.
    *   Desaparecen sktime, lightgbm y otras dependencias pesadas.
    *   Los archivos cambian de nombre: `automl_metrics.csv`, `automl_holdout.json` y `best_churn_model.joblib`.
    *   El simulador del dashboard usa `predict_proba`.
    *   El desbloqueo de dependencias se completa en la migración a Python 3.11 (#56, lotes 2–6).

## ADR 022: Python 3.11 y entorno sin vulnerabilidades conocidas (2026-12-13)
*   **Contexto:** El issue #56 reportó 42 paquetes con vulnerabilidades. El lote 1 (PR #61) corrigió lo que admitía Python 3.10. El resto exigía Python 3.11 (pillow 13, tornado 6.6, pyarrow ≥ 23) o salir de PyCaret (ADR 021).
*   **Decisión:**
    *   Pasar a Python 3.11 con pyspark 3.5.10 instalado por pip (Scala 2.12, compatible con `delta-spark_2.12:3.1.0`) y OpenJDK 17 por conda.
    *   Actualizar MLflow a 3.x con tracking local en SQLite (`mlflow.db`), porque MLflow 3 ya no acepta `./mlruns` por defecto.
    *   Reescribir `environment.yml` con solo los paquetes de primer nivel. Se declaran también los que antes solo estaban en el entorno local: rmarkdown, reticulate, ggplot2 e ipykernel para Quarto.
    *   Fijar `numpy<2` porque pyspark 3.5 no lo admite, y `pyarrow==24.0.0` porque la 26 exige numpy 2 sin declararlo y streamlit excluye la 25.
*   **Consecuencias:**
    *   pip-audit da 0 vulnerabilidades y el paso pasa a ser bloqueante en el CI.
    *   Los resultados del logit, el NPS, Markov y colas no cambian.
    *   En el AutoML solo varía AdaBoost, porque scikit-learn 1.9 cambió su algoritmo por defecto; el mejor modelo sigue siendo Gradient Boosting.
    *   Los runs antiguos de `./mlruns` se pueden migrar con `mlflow migrate-filestore` si hacen falta.
