import pandas as pd
import plotly.express as px
import pytest

from vuecore.plots.basic.bar import create_bar_plot
from vuecore.plots.basic.box import create_box_plot
from vuecore.plots.basic.histogram import create_histogram_plot
from vuecore.plots.basic.violin import create_violin_plot


@pytest.fixture
def tips() -> pd.DataFrame:
    return px.data.tips()


# Histogram: normalisation and bar mode reach the figure


def test_histogram_applies_histnorm(tips):
    # Given a table of restaurant bills
    # When a histogram is requested as a probability density
    figure = create_histogram_plot(tips, x="total_bill", histnorm="probability density")

    # Then the trace is normalised as plotly express would do it
    assert figure.data[0].histnorm == "probability density"


def test_histogram_applies_barnorm_and_barmode(tips):
    # Given a table of restaurant bills grouped by sex
    # When stacked bars normalised to percent are requested
    figure = create_histogram_plot(
        tips, x="day", color="sex", barmode="stack", barnorm="percent"
    )

    # Then the layout uses that bar mode and normalisation
    assert figure.layout.barmode == "stack"
    assert figure.layout.barnorm == "percent"


# Bar, box and violin: grouping modes reach the layout


def test_bar_applies_barmode(tips):
    # Given a table of restaurant bills grouped by sex
    # When grouped bars are requested
    figure = create_bar_plot(
        tips, x="day", y="total_bill", color="sex", barmode="group"
    )

    # Then the layout groups the bars
    assert figure.layout.barmode == "group"


def test_box_applies_boxmode(tips):
    # Given a table of restaurant bills grouped by sex
    # When overlaid boxes are requested
    figure = create_box_plot(
        tips, x="day", y="total_bill", color="sex", boxmode="overlay"
    )

    # Then the layout overlays the boxes
    assert figure.layout.boxmode == "overlay"


def test_violin_applies_violinmode(tips):
    # Given a table of restaurant bills grouped by sex
    # When overlaid violins are requested
    figure = create_violin_plot(
        tips, x="day", y="total_bill", color="sex", violinmode="overlay"
    )

    # Then the layout overlays the violins
    assert figure.layout.violinmode == "overlay"
