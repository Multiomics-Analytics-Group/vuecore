"""Shared helpers for sample-level quality control plots."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import cycle

import pandas as pd
from acore.types.exploratory_analysis import SampleQCSchema
from pandera.typing.pandas import DataFrame
from plotly.colors import qualitative

SAMPLE_QC_METRICS = {
    "missing_pct": "Missing features (%)",
    "median_peer_r": "Median within-group r",
}
DEFAULT_X_TITLE = "Sample index"
DEFAULT_COLOR = qualitative.Plotly[0]
UNASSIGNED = "Unassigned"


def validate_sample_qc(data: DataFrame[SampleQCSchema]) -> pd.DataFrame:
    """Validate a sample QC table against acore's `SampleQCSchema`."""
    return SampleQCSchema.validate(data)


def iter_groups(
    data: pd.DataFrame,
    group: str | None = None,
    text: str | None = None,
    colors: dict[str, str] | None = None,
    acquisition_order: str | None = None,
) -> Iterator[tuple[str | None, str, pd.DataFrame]]:
    """Yield label, color and rows per group, indexed by their x-axis position.

    The x-axis position is the zero-based row position or, if `acquisition_order` is
    given, the value of that column, with rows sorted by it. Groups (and hence their
    default colors) follow the order of first appearance in `data`, so colors do not
    change when an acquisition order is given.

    Each yielded frame keeps the original columns and adds '_text' with the hover
    labels: the `text` column if given, else the original index. Without `group`, a
    single ``(None, color, rows)`` tuple is yielded. Missing group values are shown
    as 'Unassigned'.
    """
    labels = data.index if text is None else data[text]
    rows = data.assign(_text=pd.Index(labels).map(str)).reset_index(drop=True)

    def to_x(points: pd.DataFrame) -> pd.DataFrame:
        if acquisition_order is None:
            return points
        return points.set_index(acquisition_order, drop=False).sort_index(kind="stable")

    colors = colors or {}
    if group is None:
        yield None, DEFAULT_COLOR, to_x(rows)
        return
    groups = rows.groupby(group, sort=False, observed=True, dropna=False)
    for (value, points), default_color in zip(groups, cycle(qualitative.Plotly)):
        label = UNASSIGNED if pd.isna(value) else str(value)
        yield label, colors.get(label, default_color), to_x(points)


def resolve_x_title(x_title: str | None, acquisition_order: str | None) -> str:
    """Return the x-axis title: `x_title`, else the acquisition order column name."""
    if x_title is not None:
        return x_title
    return acquisition_order or DEFAULT_X_TITLE


def resolve_metrics(metrics: dict[str, str] | list[str]) -> dict[str, str]:
    """Return a mapping of metric column to axis title."""
    if isinstance(metrics, dict):
        return metrics
    return {metric: metric for metric in metrics}
