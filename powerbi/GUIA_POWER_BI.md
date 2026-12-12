# Tablero de Power BI · OmniVoC

Datos en esquema estrella, listos para Power BI Desktop. Se generan desde la capa gold con:

```bash
uv run --with deltalake --with pandas --with pyarrow python scripts/export_powerbi.py
```

No incluyen `user_hash` ni el texto de las reseñas: solo métricas.

| Tabla | Filas | Clave |
|---|---|---|
| `fact_reviews.csv` | 59,795 | `review_id`; se relaciona con `dim_app` por `app_sk` y con `dim_date` por `date_key` |
| `dim_app.csv` | 13 apps de 8 bancos | `app_sk` |
| `dim_date.csv` | 1 fila por día | `date_key` (AAAAMMDD) |

**Regla NPS** (la misma de `src/core/models/nps_calculator.py`): 5 estrellas = promotor,
3-4 = pasivo, 1-2 = detractor.

## 1. Cargar y relacionar (10 min)
1. **Inicio → Obtener datos → Texto/CSV** y carga los 3 archivos de `powerbi/data/`.
   Si `date_key` aparece como texto, cámbialo a **Número entero** en Power Query.
2. **Vista de modelo:** arrastra `fact_reviews[app_sk]` → `dim_app[app_sk]` y
   `fact_reviews[date_key]` → `dim_date[date_key]`. Ambas relaciones son de varios a uno, con filtro en una dirección.
3. Marca `dim_date` como **tabla de fechas** (columna `date`).

## 2. Medidas DAX (crea una tabla vacía `_Medidas` y pégalas)
```DAX
Reseñas = COUNTROWS ( fact_reviews )
Promotores = CALCULATE ( [Reseñas], fact_reviews[nps_group] = "Promotor" )
Detractores = CALCULATE ( [Reseñas], fact_reviews[nps_group] = "Detractor" )
NPS = DIVIDE ( [Promotores] - [Detractores], [Reseñas] ) * 100
Calificación promedio = AVERAGE ( fact_reviews[rating] )
% riesgo de fuga = DIVIDE ( CALCULATE ( [Reseñas], fact_reviews[is_churn_risk] = TRUE () ), [Reseñas] )
% respondidas por el banco = DIVIDE ( CALCULATE ( [Reseñas], fact_reviews[has_bank_reply] = TRUE () ), [Reseñas] )
NPS año anterior = CALCULATE ( [NPS], SAMEPERIODLASTYEAR ( dim_date[date] ) )
```

**Control:** con todos los filtros limpios, el NPS por banco debe dar exactamente esto:
Banco Económico 55.64 · Banco Ganadero 41.20 · BCP 8.30 · BNB −1.05 · BancoSol −24.18 ·
Banco Unión −24.71 · BISA −25.39 · BMSC −44.18. Si no coincide, revisa las relaciones.

## 3. Páginas sugeridas
1. **Resumen:** tarjetas (Reseñas, NPS, Calificación promedio, % riesgo de fuga), barras de NPS
   por `bank_name` ordenadas de mayor a menor, segmentador por `year`.
2. **Tendencia:** líneas de NPS por `year_month` con `bank_name` como leyenda (limita a 3-4 bancos
   con el segmentador para que se lea).
3. **Servicio:** dispersión de `% respondidas por el banco` (X) contra `NPS` (Y), un punto por app.
   Pregunta de negocio: ¿responder reseñas se asocia a mejor NPS?
4. **Versiones:** matriz `app_name` × `app_version` con la calificación promedio, para ver qué
   versión de la app empeoró la experiencia.

## 4. Publicar en el portafolio
- Guarda el archivo como `powerbi/OmniVoC.pbix` y exporta cada página como PNG en `powerbi/img/`.
- Para un link público: **Publicar en la web** desde Power BI Service (requiere cuenta Microsoft
  de trabajo o estudiante; los datos son públicos y agregados, así que se pueden mostrar).
- Las capturas van en el README de OmniVoC, en Workana/Fiverr (gig B) y en el portafolio web.
