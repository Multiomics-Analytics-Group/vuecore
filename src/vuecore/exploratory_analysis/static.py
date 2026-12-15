# %%
"""Static (matplotlib) sample-level quality control plots."""

from __future__ import annotations

from logging import getLogger

import matplotlib.figure
import matplotlib.pyplot as plt
import pandas as pd
from acore.types.exploratory_analysis import SampleQCSchema
from pandera.typing.pandas import DataFrame

from vuecore.exploratory_analysis.common import (
    SAMPLE_QC_METRICS,
    iter_groups,
    resolve_metrics,
    resolve_x_title,
    validate_sample_qc,
)

DEFAULT_DPI = 100

logger = getLogger(__name__)


def get_sample_qc_plot_mpl(
    data: pd.DataFrame,
    metrics: dict[str, str] | list[str],
    group: str | None = None,
    colors: dict[str, str] | None = None,
    acquisition_order: str | None = None,
    x_title: str | None = None,
    title: str | None = None,
    height: int | None = None,
    width: int = 900,
) -> matplotlib.figure.Figure:
    """Plot per-sample metrics in stacked panels with a shared x-axis.

    Works with any DataFrame holding one row per sample. The x-axis uses
    zero-based row positions in the supplied order, or the values of the
    `acquisition_order` column if given.

    Parameters
    ----------
    data : pd.DataFrame
        One row per sample with the metric columns.
    metrics : dict[str, str] or list[str]
        Metric columns, one panel each from top to bottom. A dict maps each column
        to its y-axis title; with a list the column names are used as titles.
    group : str, optional
        Column with sample groups, translating into colors and legend entries.
    colors : dict[str, str], optional
        Colors keyed by group labels as shown in the legend. Groups without an
        assigned color use the default palette.
    acquisition_order : str, optional
        Column with the acquisition order of the samples. If given,
        it is used as x-axis position and samples are sorted by it.
    x_title : str, optional
        Title of the shared x-axis. Defaults to the `acquisition_order` column name
        if given, else 'Sample index'.
    title : str, optional
        Title of the figure.
    height : int, optional
        Figure height in pixels at 100 DPI. Defaults to 250 per panel.
    width : int, optional
        Figure width in pixels at 100 DPI.

    Returns
    -------
    matplotlib.figure.Figure
        The stacked metric panels.
    """
    metrics = resolve_metrics(metrics)
    x_title = resolve_x_title(x_title, acquisition_order)
    n_rows = len(metrics)
    height = height or 250 * n_rows
    fig, axes = plt.subplots(
        n_rows,
        1,
        sharex=True,
        squeeze=False,
        figsize=(width / DEFAULT_DPI, height / DEFAULT_DPI),
        dpi=DEFAULT_DPI,
        layout="constrained",
    )
    axes = axes[:, 0]
    for label, color, points in iter_groups(
        data, group=group, colors=colors, acquisition_order=acquisition_order
    ):
        for ax, metric in zip(axes, metrics):
            measured = points.dropna(subset=[metric])
            if measured.empty:
                continue
            ax.scatter(
                measured.index, measured[metric], color=color, label=label, alpha=0.75
            )

    for ax, y_title in zip(axes, metrics.values()):
        ax.set_ylabel(y_title)
    axes[-1].set_xlabel(x_title)
    if group is not None and axes[0].collections:
        axes[0].legend(ncol=4, frameon=False)
    if title:
        fig.suptitle(title)
    return fig


# acore related plotting function using a defined type in acore.types
def get_sample_qc_plot(
    data: DataFrame[SampleQCSchema],
    acquisition_order: str | None = None,
    colors: dict[str, str] | None = None,
    title: str | None = None,
    height: int = 500,
    width: int = 900,
    **kwargs: object,
) -> matplotlib.figure.Figure:
    """Plot sample missingness and within-group correlation with matplotlib.

    Parameters
    ----------
    data : DataFrame[SampleQCSchema]
        Output of ``acore.exploratory_analysis.qc.sample_qc``. The shared x-axis
        uses zero-based row positions in the supplied order.
    acquisition_order : str, optional
        Column in `data` with the acquisition order of the samples,
        e.g. joined to the ``sample_qc`` output. If given, it is used as x-axis
        position and title, and samples are sorted by it.
    colors : dict[str, str], optional
        Colors keyed by group labels as shown in the legend. Groups without an
        assigned color use the default palette.
    title : str, optional
        Title of the figure.
    height : int, optional
        Figure height in pixels at 100 DPI.
    width : int, optional
        Figure width in pixels at 100 DPI.
    **kwargs : dict
        Additional keyword arguments for API parity with the interactive
        version. Static figures do not render hover tooltips.

    Returns
    -------
    matplotlib.figure.Figure
        The two QC panels in a single static figure.

    Examples
    --------
    >>> figure = get_sample_qc_plot(sample_qc(intensities, group="group"))
    """
    if kwargs:
        logger.info(f"Additional unused kwargs passed to get_sample_qc_plot: {kwargs}")
    return get_sample_qc_plot_mpl(
        validate_sample_qc(data),
        metrics=SAMPLE_QC_METRICS,
        group="group",
        colors=colors,
        acquisition_order=acquisition_order,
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
    intensities = pd.read_csv(fname, index_col="sample")
    acquisition_order = intensities.pop("acquisition_order")
    qc_results = sample_qc(intensities, group="group").join(acquisition_order)

    figure = get_sample_qc_plot(qc_results, acquisition_order="acquisition_order")

# %%
