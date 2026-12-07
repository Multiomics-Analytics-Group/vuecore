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

STUDY_POSITIONS = [0, 1, 3, 4, 6, 7, 9, 10]
QC_POSITIONS = [2, 5, 8, 11]
# S-07 (position 9) has too few observed features for a peer correlation
STUDY_POSITIONS_WITH_R = [0, 1, 3, 4, 6, 7, 10]


@pytest.fixture
def sample_qc():
    intensities = pd.read_csv(DATA_FILE, index_col="sample")
    return compute_sample_qc(intensities)


def test_interactive_sample_qc_uses_shared_row_positions(sample_qc):
    fig = get_sample_qc_plot_interactive(sample_qc)
    upper = [trace for trace in fig.data if trace.xaxis == "x"]
    lower = [trace for trace in fig.data if trace.xaxis == "x2"]

    assert fig.layout.xaxis.matches == "x2"
    assert [trace.name for trace in upper] == ["Study", "QC"]
    assert list(upper[0].x) == STUDY_POSITIONS
    assert list(upper[1].x) == QC_POSITIONS
    assert list(upper[1].hovertext) == ["QC-01", "QC-02", "QC-03", "QC-04"]
    assert "S-07" in upper[0].hovertext
    assert len(lower) == 2
    assert list(lower[0].x) == STUDY_POSITIONS_WITH_R
    assert "S-07" not in lower[0].hovertext
    assert list(lower[1].x) == QC_POSITIONS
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
        ] == [STUDY_POSITIONS, QC_POSITIONS]
        assert [
            points.get_offsets()[:, 0].tolist() for points in lower.collections
        ] == [STUDY_POSITIONS_WITH_R, QC_POSITIONS]
    finally:
        plt.close(fig)


@pytest.fixture
def intensities():
    return pd.read_csv(DATA_FILE, index_col="sample")


def test_plotly_any_dataframe_metrics_and_hover_text(intensities):
    metrics = intensities[["feature_1", "feature_2", "feature_5"]].assign(
        name=lambda df: "sample " + df.index
    )
    fig = get_sample_qc_plot_plotly(
        metrics, metrics=["feature_1", "feature_2", "feature_5"], text="name"
    )

    assert [trace.xaxis for trace in fig.data] == ["x", "x2", "x3"]
    assert all(not trace.showlegend for trace in fig.data)
    assert fig.data[0].hovertext[0] == "sample S-08"
    assert fig.layout.yaxis3.title.text == "feature_5"
    # S-05 and S-07 miss feature_5
    assert 4 not in fig.data[2].x and 9 not in fig.data[2].x


def test_plotly_group_colors_and_titles(intensities):
    fig = get_sample_qc_plot_plotly(
        intensities,
        metrics={"feature_1": "Feature 1"},
        group="group",
        colors={"QC": "black"},
    )

    assert [trace.name for trace in fig.data] == ["Study", "QC"]
    assert fig.data[1].marker.color == "black"
    assert fig.layout.yaxis.title.text == "Feature 1"


def test_mpl_any_dataframe_metrics(intensities):
    fig = get_sample_qc_plot_mpl(
        intensities, metrics=["feature_1", "feature_2"], group="group"
    )
    try:
        assert len(fig.axes) == 2
        assert fig.axes[1].get_ylabel() == "feature_2"
        labels = [text.get_text() for text in fig.axes[0].get_legend().get_texts()]
        assert labels == ["Study", "QC"]
    finally:
        plt.close(fig)
