from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest
from acore.exploratory_analysis.qc import sample_qc as compute_sample_qc

from vuecore.exploratory_analysis import (
    get_sample_qc_plot_interactive,
    get_sample_qc_plot_mpl,
    get_sample_qc_plot_plotly,
    get_sample_qc_plot_static,
)

DATA_FILE = Path(__file__).parent / "data" / "sample_qc_data.csv"

# rows are sorted by sample name, not by acquisition order
QC_POSITIONS = [0, 1, 2, 3]
STUDY_POSITIONS = [4, 5, 6, 7, 8, 9, 10, 11]
# S-07 (position 8) has too few observed features for a peer correlation
STUDY_POSITIONS_WITH_R = [4, 5, 6, 7, 9, 10, 11]
QC_ACQUISITION_ORDER = [3, 6, 9, 12]
STUDY_ACQUISITION_ORDER = [1, 2, 4, 5, 7, 8, 10, 11]
STUDY_ACQUISITION_LABELS = [
    "S-08",
    "S-03",
    "S-12",
    "S-05",
    "S-10",
    "S-02",
    "S-07",
    "S-04",
]


@pytest.fixture
def intensities():
    return pd.read_csv(DATA_FILE, index_col="sample")


@pytest.fixture
def sample_qc(intensities):
    acquisition_order = intensities.pop("acquisition_order")
    return compute_sample_qc(intensities, group="group").join(acquisition_order)


def test_interactive_sample_qc_uses_shared_row_positions(sample_qc):
    fig = get_sample_qc_plot_interactive(sample_qc)
    upper = [trace for trace in fig.data if trace.xaxis == "x"]
    lower = [trace for trace in fig.data if trace.xaxis == "x2"]

    assert fig.layout.xaxis.matches == "x2"
    assert [trace.name for trace in upper] == ["QC", "Study"]
    assert list(upper[0].x) == QC_POSITIONS
    assert list(upper[1].x) == STUDY_POSITIONS
    assert list(upper[0].hovertext) == ["QC-01", "QC-02", "QC-03", "QC-04"]
    assert "S-07" in upper[1].hovertext
    assert len(lower) == 2
    assert list(lower[0].x) == QC_POSITIONS
    assert list(lower[1].x) == STUDY_POSITIONS_WITH_R
    assert "S-07" not in lower[1].hovertext
    assert fig.layout.xaxis2.title.text == "Sample index"
    for top, bottom in zip(upper, lower):
        assert bottom.legendgroup == top.legendgroup
        assert bottom.marker.color == top.marker.color


def test_static_sample_qc_uses_shared_row_positions(sample_qc):
    fig = get_sample_qc_plot_static(sample_qc)
    try:
        upper, lower = fig.axes
        assert upper.get_shared_x_axes().joined(upper, lower)
        assert [
            points.get_offsets()[:, 0].tolist() for points in upper.collections
        ] == [QC_POSITIONS, STUDY_POSITIONS]
        assert [
            points.get_offsets()[:, 0].tolist() for points in lower.collections
        ] == [QC_POSITIONS, STUDY_POSITIONS_WITH_R]
    finally:
        plt.close(fig)


def test_interactive_sample_qc_acquisition_order(sample_qc):
    default = get_sample_qc_plot_interactive(sample_qc)
    fig = get_sample_qc_plot_interactive(
        sample_qc, acquisition_order="acquisition_order"
    )
    upper = [trace for trace in fig.data if trace.xaxis == "x"]

    assert list(upper[0].x) == QC_ACQUISITION_ORDER
    assert list(upper[1].x) == STUDY_ACQUISITION_ORDER
    assert list(upper[1].hovertext) == STUDY_ACQUISITION_LABELS
    assert fig.layout.xaxis2.title.text == "acquisition_order"
    assert "acquisition_order: %{x}" in upper[0].hovertemplate
    # group colors do not depend on the sample order
    assert [t.marker.color for t in fig.data] == [t.marker.color for t in default.data]


def test_static_sample_qc_acquisition_order(sample_qc):
    fig = get_sample_qc_plot_static(sample_qc, acquisition_order="acquisition_order")
    try:
        upper, lower = fig.axes
        assert [
            points.get_offsets()[:, 0].tolist() for points in upper.collections
        ] == [QC_ACQUISITION_ORDER, STUDY_ACQUISITION_ORDER]
        assert lower.get_xlabel() == "acquisition_order"
    finally:
        plt.close(fig)


def test_plotly_acquisition_order_with_custom_x_title(intensities):
    fig = get_sample_qc_plot_plotly(
        intensities,
        metrics=["feature_1"],
        acquisition_order="acquisition_order",
        x_title="Acquisition order",
    )

    assert list(fig.data[0].x) == list(range(1, 13))
    assert fig.data[0].hovertext[0] == "S-08"
    assert fig.layout.xaxis.title.text == "Acquisition order"


def test_plotly_any_dataframe_metrics_and_hover_text(intensities):
    metrics = intensities[["feature_1", "feature_2", "feature_5"]].assign(
        name=lambda df: "sample " + df.index
    )
    fig = get_sample_qc_plot_plotly(
        metrics, metrics=["feature_1", "feature_2", "feature_5"], text="name"
    )

    assert [trace.xaxis for trace in fig.data] == ["x", "x2", "x3"]
    assert all(not trace.showlegend for trace in fig.data)
    assert fig.data[0].hovertext[0] == "sample QC-01"
    assert fig.layout.yaxis3.title.text == "feature_5"
    # S-05 and S-07 miss feature_5
    assert 7 not in fig.data[2].x and 8 not in fig.data[2].x


def test_plotly_group_colors_and_titles(intensities):
    fig = get_sample_qc_plot_plotly(
        intensities,
        metrics={"feature_1": "Feature 1"},
        group="group",
        colors={"QC": "black"},
    )

    assert [trace.name for trace in fig.data] == ["QC", "Study"]
    assert fig.data[0].marker.color == "black"
    assert fig.layout.yaxis.title.text == "Feature 1"


def test_mpl_any_dataframe_metrics(intensities):
    fig = get_sample_qc_plot_mpl(
        intensities, metrics=["feature_1", "feature_2"], group="group"
    )
    try:
        assert len(fig.axes) == 2
        assert fig.axes[1].get_ylabel() == "feature_2"
        labels = [text.get_text() for text in fig.axes[0].get_legend().get_texts()]
        assert labels == ["QC", "Study"]
    finally:
        plt.close(fig)
