from pathlib import Path

import pandas as pd
import pytest

from vuecore.dimensionality_reduction import get_embedding_plot_plotly

DATA_DIR = Path(__file__).parent / "data"


@pytest.fixture
def components() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "pca_components.csv")


@pytest.fixture
def loadings_with_feature_index() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "pca_loadings.csv", index_col=0).head(2)


@pytest.fixture
def loadings_from_file() -> pd.DataFrame:
    """Loadings read without an index column, so the index is 0, 1, ..."""
    return pd.read_csv(DATA_DIR / "pca_loadings.csv").head(2)


def annotation_texts(figure) -> list[str]:
    return [annotation.text for annotation in figure.layout.annotations]


# Interactive embedding plot: loadings are labelled by the index or a named column


def test_loadings_are_labelled_by_the_index_by_default(
    components, loadings_with_feature_index
):
    # Given loadings with the feature names in the index
    # When they are drawn without naming a label column
    figure = get_embedding_plot_plotly(components, loadings=loadings_with_feature_index)

    # Then the arrows carry the feature names from the index
    assert annotation_texts(figure) == ["petal length (cm)", "sepal length (cm)"]


def test_loadings_are_labelled_by_the_named_column(components, loadings_from_file):
    # Given loadings read from a file, with the feature names in a column
    assert loadings_from_file.index.tolist() == [0, 1]

    # When the label column is named
    figure = get_embedding_plot_plotly(
        components, loadings=loadings_from_file, loadings_label="feature"
    )

    # Then the arrows and their hover text carry the feature names, not 0, 1
    assert annotation_texts(figure) == ["petal length (cm)", "sepal length (cm)"]
    loading_traces = [trace for trace in figure.data if trace.mode == "markers+lines"]
    assert [trace.name for trace in loading_traces] == [
        "petal length (cm)",
        "sepal length (cm)",
    ]
    assert loading_traces[0].text.startswith("petal length (cm) loading:")
