"""Compatibilidad entre dependencias que pip no verifica (issue #56)."""

import pandas as pd


def test_pyarrow_works_with_installed_numpy():
    # pyarrow no declara numpy como dependencia: la 26 importa pero falla con numpy 1.x al usarla,
    # y el dashboard (st.dataframe) lo silenciaba como "no se encontraron resultados".
    import pyarrow as pa

    table = pa.Table.from_pandas(pd.DataFrame({"a": [1, 2], "b": ["x", "y"]}))
    assert table.num_rows == 2


def test_styled_metrics_table_renders():
    df = pd.DataFrame(
        {
            "Model": ["a", "b"],
            "Accuracy": [0.7, 0.6],
            "AUC": [0.78, 0.7],
            "F1": [0.6, 0.5],
        }
    )
    html = df.style.highlight_max(axis=0, subset=["Accuracy", "AUC", "F1"]).to_html()
    assert "background-color" in html


def test_python_version():
    import sys

    assert sys.version_info >= (3, 11)
