import pandas as pd
import plotly.express as px
import pytest

from vuecore.plots.basic.bar import create_bar_plot


@pytest.fixture
def medals_wide() -> pd.DataFrame:
    return px.data.medals_wide()


# Bar plot: wide-form data, one bar trace per listed column


def test_bar_plot_accepts_a_list_of_columns_as_y(medals_wide):
    # Given medal counts with one column per medal type
    # When the medal columns are passed together as y
    figure = create_bar_plot(medals_wide, x="nation", y=["gold", "silver", "bronze"])

    # Then each medal type becomes its own bar trace, as with plotly express
    assert [trace.name for trace in figure.data] == ["gold", "silver", "bronze"]


def test_bar_plot_with_a_list_of_columns_keeps_the_value_axis_title(medals_wide):
    # Given medal counts with one column per medal type
    # When the medal columns are passed together as y
    figure = create_bar_plot(medals_wide, x="nation", y=["gold", "silver", "bronze"])

    # Then the y axis keeps plotly express' title for wide-form values
    assert figure.layout.yaxis.title.text == "value"
    assert figure.layout.xaxis.title.text == "Nation"


def test_bar_plot_with_a_list_of_columns_accepts_labels(medals_wide):
    # Given medal counts and a label for the nation column
    # When the medal columns are passed together as y
    figure = create_bar_plot(
        medals_wide,
        x="nation",
        y=["gold", "silver", "bronze"],
        labels={"nation": "Country"},
    )

    # Then the x axis uses the label
    assert figure.layout.xaxis.title.text == "Country"
