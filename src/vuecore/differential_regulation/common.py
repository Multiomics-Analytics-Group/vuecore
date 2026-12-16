from __future__ import annotations

from logging import getLogger

import numpy as np
import pandas as pd
from acore.types.differential_analysis import (
    AncovaSchema,
    AnovaSchema,
    AnovaSchemaMultiGroup,
)
from pandera.typing.pandas import DataFrame

try:  # added to acore together with acore.differential_regulation.run_deseq2
    from acore.types.differential_analysis import Deseq2Schema
except ImportError:  # pragma: no cover - older acore versions
    Deseq2Schema = None

DEFAULT_COMPARISON_SEPARATOR = "~"
NOT_REGULATED = "not regulated"
DEFAULT_NOT_REGULATED_COLOR = "lightgrey"
DEFAULT_GROUP_COLORS = ["#3288bd", "#cb181d"]

logger = getLogger(__name__)


def validate_differential_regulation(
    data: (
        DataFrame[AnovaSchema]
        | DataFrame[AnovaSchemaMultiGroup]
        | DataFrame[AncovaSchema]
        | DataFrame[Deseq2Schema]
    ),
) -> pd.DataFrame:
    """Validate against the schema of the analysis, depending on the columns.

    Results of an ANOVA with more than two groups carry the 'posthoc ...' columns and are
    validated against `AnovaSchemaMultiGroup`, ANCOVA results ('coef') against
    `AncovaSchema`, DESeq2 results ('baseMean') against `Deseq2Schema` and all others
    against `AnovaSchema`. Feature identifiers are expected in the 'identifier' column.

    Raises
    ------
    ImportError
        If DESeq2 results are passed, but the installed acore has no `Deseq2Schema`.
    """
    if "posthoc Paired" in data.columns:
        return AnovaSchemaMultiGroup.validate(data)
    elif "coef" in data.columns:
        return AncovaSchema.validate(data)
    elif "baseMean" in data.columns:
        if Deseq2Schema is None:
            raise ImportError(
                "Plotting DESeq2 results needs a version of acore that provides "
                "acore.types.differential_analysis.Deseq2Schema "
                "(acore.differential_regulation.run_deseq2). Please update acore."
            )
        return Deseq2Schema.validate(data)
    return AnovaSchema.validate(data)


def is_deseq2_result(data: pd.DataFrame) -> bool:
    """Whether `data` are DESeq2 results (acore's `run_deseq2`), based on 'baseMean'."""
    return "baseMean" in data.columns


def add_comparison_column(
    df: pd.DataFrame, separator: str = DEFAULT_COMPARISON_SEPARATOR
) -> tuple[pd.DataFrame, str]:
    """Return a copy and the column containing comparison identifiers."""
    if "comparison" in df.columns:
        logger.warning(
            "The input DataFrame already has a 'comparison' column, so none is added."
        )
        return df, "comparison"
    if "posthoc comparison" in df.columns:
        logger.warning(
            "The input DataFrame has a 'posthoc comparison' column; adding a "
            "standardized 'comparison' column from 'group1' and 'group2'."
        )
    df = df.copy()
    df["comparison"] = df["group1"] + separator + df["group2"]
    return df, "comparison"


def assign_regulation(
    df: pd.DataFrame,
    group1: str,
    group2: str,
    col_rejected: str = "rejected",
    col_log2fc: str = "log2FC",
) -> pd.Series:
    """Label each row as 'upregulated in <group>' or 'not regulated'.

    Rejected rows with a positive fold change are 'upregulated in group1', those with a
    negative one 'upregulated in group2'; everything else is 'not regulated'.
    """
    rejected = df[col_rejected].astype(bool)
    return pd.Series(
        np.select(
            [rejected & (df[col_log2fc] > 0), rejected & (df[col_log2fc] < 0)],
            [f"upregulated in {group1}", f"upregulated in {group2}"],
            default=NOT_REGULATED,
        ),
        index=df.index,
        name="regulation",
    )


def label_top_n(df: pd.DataFrame, col_sort: str, top_n: int) -> pd.Series:
    """Index values of the `top_n` rows with the smallest `col_sort`, else ''."""
    labels = pd.Series("", index=df.index, name="label", dtype=object)
    top = df[col_sort].nsmallest(top_n).index
    labels.loc[top] = top.astype(str)
    return labels


def format_comparison_title(
    base_title: str, comparison_key: str, separator: str = DEFAULT_COMPARISON_SEPARATOR
) -> str:
    """Build a readable figure title from base title and comparison key."""
    if separator not in comparison_key:
        return f"{base_title} {comparison_key}"
    group_1, group_2 = comparison_key.split(separator, 1)
    return f"{base_title} {group_1} vs {group_2}"


def build_color_map(
    group1: str,
    group2: str,
    colors: dict[str, str] | list[str] | None = None,
) -> dict[str, str]:
    """Map the regulation labels to colors.

    A dict is returned as-is. A list of two colors is used for 'upregulated in group1' and
    'upregulated in group2' (in that order); 'not regulated' is always light grey.
    """
    if isinstance(colors, dict):
        return colors
    palette = colors if colors is not None else DEFAULT_GROUP_COLORS
    return {
        NOT_REGULATED: DEFAULT_NOT_REGULATED_COLOR,
        f"upregulated in {group1}": palette[0],
        f"upregulated in {group2}": palette[1],
    }


def prepare_comparison_data(
    data: pd.DataFrame, comparison: str | None = None, top_n: int = 20
) -> tuple[pd.DataFrame, str, str, str]:
    """Validate results and select one comparison, annotated for plotting.

    The 'identifier' column is moved to the index. Adds a 'regulation' column (see
    `assign_regulation`) and a 'label' column with the feature names of the `top_n`
    smallest p-values (see `label_top_n`). Post-hoc columns are used when present, i.e.
    for results of an ANOVA with more than two groups.

    Parameters
    ----------
    data : pd.DataFrame
        Differential regulation results, with the feature identifiers in the 'identifier'
        column.
    comparison : str, optional
        Comparison to select as 'group1~group2'. Required when more than one
        comparison is present; inferred automatically when there is only one.
    top_n : int, optional
        Number of features with the smallest p-values to label.

    Returns
    -------
    tuple[pd.DataFrame, str, str, str]
        Rows of the selected comparison, 'group1', 'group2' and the comparison key.

    Raises
    ------
    ValueError
        If `comparison` is missing although several are available, or is unknown.
    """
    df = validate_differential_regulation(data).set_index("identifier")
    df, col_comparison = add_comparison_column(df)
    col_rejected = (
        "posthoc rejected" if "posthoc rejected" in df.columns else "rejected"
    )
    col_sort = "posthoc pvalue" if "posthoc pvalue" in df.columns else "pvalue"

    available = sorted(df[col_comparison].unique())
    if comparison is None:
        if len(available) > 1:
            raise ValueError(
                "Multiple comparisons are available: "
                f"{', '.join(available)}. Pass `comparison` to select one."
            )
        comparison = available[0]
    elif comparison not in available:
        raise ValueError(
            f"Comparison '{comparison}' not found. Available comparisons: "
            f"{', '.join(available)}."
        )

    df = df.loc[df[col_comparison] == comparison].copy()
    group1, group2 = df["group1"].iloc[0], df["group2"].iloc[0]
    df["regulation"] = assign_regulation(df, group1, group2, col_rejected=col_rejected)
    df["label"] = label_top_n(df=df, col_sort=col_sort, top_n=top_n)
    return df, group1, group2, comparison
