from io import StringIO

import matplotlib
import pandas as pd
import pytest

from vuecore.differential_regulation import (
    get_volcano_plot_mpl,
    get_volcano_plot_plotly,
)

matplotlib.use("Agg")


@pytest.fixture
def volcano_table_from_csv() -> pd.DataFrame:
    """Ten features, five of them labelled, read back from a CSV file.

    Writing and reading a CSV turns the empty labels into NaN, as happens to
    any table a caller loads from a file.
    """
    table = pd.DataFrame(
        {
            "log2FC": [-2.0, -1.5, -1.0, -0.5, 0.1, 0.2, 0.5, 1.0, 1.5, 2.0],
            "-log10 pvalue": [5.0, 4.0, 3.0, 1.0, 0.5, 0.4, 1.2, 3.5, 4.5, 6.0],
            "label": ["A", "B", "C", "", "", "", "", "", "D", "E"],
        },
        index=[f"protein_{number}" for number in range(10)],
    )
    csv_text = table.to_csv()
    return pd.read_csv(StringIO(csv_text), index_col=0)


# Volcano plots: missing labels are skipped, not drawn as the text "nan"


def test_csv_round_trip_turns_empty_labels_into_nan(volcano_table_from_csv):
    # Given a volcano table read from a CSV file
    # When its label column is inspected
    missing_labels = volcano_table_from_csv["label"].isna().sum()

    # Then the five empty labels are NaN
    assert missing_labels == 5


def test_mpl_volcano_draws_only_present_labels(volcano_table_from_csv):
    # Given a volcano table with five labels and five NaN labels
    # When it is plotted with matplotlib
    figure = get_volcano_plot_mpl(volcano_table_from_csv, text="label")

    # Then only the five present labels are drawn
    drawn_labels = [text.get_text() for text in figure.axes[0].texts]
    assert drawn_labels == ["A", "B", "C", "D", "E"]


def test_plotly_volcano_draws_no_nan_text(volcano_table_from_csv):
    # Given a volcano table with five labels and five NaN labels
    # When it is plotted with plotly
    figure = get_volcano_plot_plotly(volcano_table_from_csv, text="label")

    # Then the missing labels are empty and none reads "nan"
    drawn_labels = [text for trace in figure.data for text in trace.text]
    assert "nan" not in [str(text).lower() for text in drawn_labels]
    assert [text for text in drawn_labels if text] == ["A", "B", "C", "D", "E"]


def test_plotly_volcano_leaves_the_callers_table_unchanged(volcano_table_from_csv):
    # Given a volcano table with NaN labels
    # When it is plotted with plotly
    get_volcano_plot_plotly(volcano_table_from_csv, text="label")

    # Then the caller's label column still holds its NaN values
    assert volcano_table_from_csv["label"].isna().sum() == 5
