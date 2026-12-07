# %%
"""Interactive (plotly) sample-level quality control plots."""

from __future__ import annotations

from logging import getLogger

import pandas as pd
import plotly.graph_objects as go
from acore.types.exploratory_analysis import SampleQCSchema
from pandera.typing.pandas import DataFrame
from plotly.subplots import make_subplots

from vuecore.exploratory_analysis.common import (
    DEFAULT_X_TITLE,
    SAMPLE_QC_METRICS,
    iter_groups,
    resolve_metrics,
    validate_sample_qc,
)

logger = getLogger(__name__)


def get_sample_qc_plot_plotly(
    data: pd.DataFrame,
    metrics: dict[str, str] | list[str],
    group: str | None = None,
    text: str | None = None,
    colors: dict[str, str] | None = None,
    x_title: str = DEFAULT_X_TITLE,
    title: str | None = None,
    height: int | None = None,
    width: int | None = None,
) -> go.Figure:
    """Plot per-sample metrics in stacked panels with linked x-axes.

    Works with any DataFrame holding one row per sample. The x-axis uses
    zero-based row positions in the supplied order, so sort the data beforehand to
    show e.g. the injection order.

    Parameters
    ----------
    data : pd.DataFrame
        One row per sample with the metric columns.
    metrics : dict[str, str] or list[str]
        Metric columns, one panel each from top to bottom. A dict maps each column
        to its y-axis title; with a list the column names are used as titles.
    group : str, optional
        Column with sample groups, translating into colors and legend entries.
    text : str, optional
        Column with the sample labels shown on hover. Defaults to the index.
    colors : dict[str, str], optional
        Colors keyed by group labels as shown in the legend. Groups without an
        assigned color use the default palette.
    x_title : str, optional
        Title of the shared x-axis.
    title : str, optional
        Title of the figure.
    height : int, optional
        Figure height in pixels. Defaults to 250 per panel.
    width : int, optional
        Figure width in pixels.

    Returns
    -------
    plotly.graph_objects.Figure
        The stacked metric panels.
    """
    metrics = resolve_metrics(metrics)
    n_rows = len(metrics)
    fig = make_subplots(
        rows=n_rows, cols=1, shared_xaxes=True, vertical_spacing=0.16 / n_rows
    )
    groups = iter_groups(data, group=group, text=text, colors=colors)
    for group_index, (label, color, points) in enumerate(groups):
        for row, (metric, y_title) in enumerate(metrics.items(), start=1):
            measured = points.dropna(subset=[metric])
            if measured.empty:
                continue
            fig.add_trace(
                go.Scatter(
                    x=measured.index,
                    y=measured[metric],
                    mode="markers",
                    marker={"color": color, "opacity": 0.75},
                    name=label,
                    legendgroup=str(group_index),
                    showlegend=label is not None and row == 1,
                    hovertext=measured["_text"],
                    hovertemplate=(
                        f"<b>%{{hovertext}}</b><br>{x_title}: %{{x}}<br>"
                        f"{y_title}: %{{y:.3g}}"
                        + (
                            "<extra>%{fullData.name}</extra>"
                            if label
                            else "<extra></extra>"
                        )
                    ),
                ),
                row=row,
                col=1,
            )

    for row, y_title in enumerate(metrics.values(), start=1):
        fig.update_yaxes(title_text=y_title, row=row, col=1)
    fig.update_xaxes(title_text=x_title, row=n_rows, col=1)
    fig.update_layout(
        template="plotly_white",
        title=title,
        height=height or 250 * n_rows,
        width=width,
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02},
    )
    return fig


# acore related plotting function using a defined type in acore.types
def get_sample_qc_plot(
    data: DataFrame[SampleQCSchema],
    colors: dict[str, str] | None = None,
    title: str | None = None,
    height: int = 500,
    width: int | None = None,
    **kwargs: object,
) -> go.Figure:
    """Plot sample missingness and within-group correlation with linked x-axes.

    Parameters
    ----------
    data : DataFrame[SampleQCSchema]
        Output of ``acore.exploratory_analysis.qc.sample_qc``. The x-axis uses
        zero-based row positions in the supplied order. The original index
        labels appear on hover.
    colors : dict[str, str], optional
        Colors keyed by group labels as shown in the legend. Groups without an
        assigned color use the default palette.
    title : str, optional
        Title of the figure.
    height : int, optional
        Figure height in pixels.
    width : int, optional
        Figure width in pixels.
    **kwargs : dict
        Additional keyword arguments for API parity with the static version.

    Returns
    -------
    plotly.graph_objects.Figure
        The two QC panels in a single interactive figure.

    Examples
    --------
    >>> figure = get_sample_qc_plot(sample_qc(intensities))
    """
    if kwargs:
        logger.info(f"Additional unused kwargs passed to get_sample_qc_plot: {kwargs}")
    return get_sample_qc_plot_plotly(
        validate_sample_qc(data),
        metrics=SAMPLE_QC_METRICS,
        group="group",
        colors=colors,
        title=title,
        height=height,
        width=width,
    )


# %%
if __name__ == "__main__":
    # %%
    from pathlib import Path

    from acore.exploratory_analysis.qc import sample_qc

    fname = Path(__file__).resolve().parents[3] / "tests/data/sample_qc_data.csv"
    qc_results = sample_qc(pd.read_csv(fname, index_col="sample"))

    figure = get_sample_qc_plot(qc_results)
    figure.show()

# %%
