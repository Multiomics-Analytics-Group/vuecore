# %% [markdown]
# # Enrichment Analysis Plots
#
# Loads an example file created using acore. Presents the current plotting functions for
# an enrichment analysis result. The functions are available in the [`vuecore.enrichment_analysis` module](vuecore.enrichment_analysis).
#
# ## Overview
# For both static and interactive versions of the plots:
# - show acore related function that checks the input for compatibility
#   ([`EnrichmentAnalysisSchema`](acore.types.EnrichmentAnalysisSchema)) and calls the
#   backend specific plotting function with the required parameters.
# - show manually calling the backend specific plotting function with the required
#   parameters. For these, the setup of the data is the responsibility of the user. The
#   function will not check for compatibility and accepts [`DataFrame`s](pandas.DataFrame)
#   with only the required columns for that plot.

# %% tags=["hide-output"]
# %pip install vuecore

# %%
from pathlib import Path

import numpy as np
import pandas as pd

from vuecore.enrichment_analysis import (
    get_enrichment_plot_interactive,
    get_enrichment_plot_static,
)
from vuecore.enrichment_analysis.interactive import get_enrichment_plot_plotly

# DEFAULT_DPI should move
from vuecore.enrichment_analysis.static import (
    DEFAULT_DPI,
    get_enrichment_plot_mpl,
)

# %% [markdown]
# # Load example data
# - compatible with the `EnrichmentAnalysisSchema` type in acore.types

# %%
fname = "../../tests/data/enrichment_analysis.csv"
fname_url = (
    "https://raw.githubusercontent.com/Multiomics-Analytics-Group/"
    "vuecore/refs/heads/main/tests/data/enrichment_analysis.csv"
)

if not Path(fname).exists():
    fname = fname_url
enrichment_results = pd.read_csv(fname, index_col=0).reset_index(drop=True)
enrichment_results

# %% [markdown]
# ## Reduced dataset for manual plotting function calling
# For illustration we will create a reduced dataset for manual plotting function calling.
# - here we only have one comparison, but for illustration we keep the boilerplate code
#   (show code) it as if there were multiple comparisons. The user has to select one of
#   the available comparisons for plotting. Most importantly, each category of the `direction`
#   column will be plotted in a different color. The `foreground` column will be used to
#   scale the marker size.


# %%
sel_columns = [
    "terms",
    # "identifiers",
    "foreground",
    # "background",
    # "foreground_pop",
    # "background_pop",
    "odds_ratio",
    "odds_ratio_lower",
    "pvalue",
    "padj",
    "rejected",
    "direction",
    # "comparison",
]
selected_comparison = "control~10 µm sulforaphane"
df = (
    enrichment_results.query(f"comparison == '{selected_comparison}' and rejected")[
        sel_columns
    ]
    .copy()
    .sort_values(by=["direction", "padj"], ascending=False)
    .reset_index(drop=True)
)
df["x"] = -np.log10(df["pvalue"])
df

# %% [markdown]
# # Scatter Plot (Static)

# %% [markdown]
# Acore function has defaults for the result type
# - the default size reflects in the width and height standards of journals

# %%
help(get_enrichment_plot_static)

# %%
static_fig = get_enrichment_plot_static(
    enrichment_results,
)
print(
    f"Static figure size (inches based on DPI {DEFAULT_DPI}):"
    f" {static_fig.get_size_inches()}"
)
# %% [markdown]
# which can be adjusted.

# %%
static_fig = get_enrichment_plot_static(
    enrichment_results,
    width=900,
    height=500,
)
# re-creating the legend resets the marker sizes to the data-driven ones
print(
    f"Static figure size (inches based on DPI {DEFAULT_DPI}):"
    f" {static_fig.get_size_inches()}"
)

# %% [markdown]
# ## Manual calling of matplotlib (mpl) related function
# - data has to make sense for the plot
# - size and other details can be adjusted
# - no predefined ordering


# %%
help(get_enrichment_plot_mpl)

# %%
static_fig = get_enrichment_plot_mpl(
    df=df,
    comparison_key=selected_comparison,
    col_color="x",
    col_x="odds_ratio_lower",
    x_label="Lower bound of odds ratio (linear scale)",
    log_x=False,
    group="direction",
    width=900,
    height=500,
    title="Control vs. 10 µm sulforaphane (manual)",
    cmap="viridis_r",  # points are colored by adjusted p-value, shapes by group
)
print(
    f"Static figure size (inches based on DPI {DEFAULT_DPI}):"
    f" {static_fig.get_size_inches()}"
)

# %% [markdown]
# # Scatter Plot (Interactive)

# %% [markdown]
# Acore function has defaults for the result type

# %%
help(get_enrichment_plot_interactive)

# %%
interactive_fig = get_enrichment_plot_interactive(
    enrichment_results, width=790, height=500
)
interactive_fig

# %% [markdown]
# ## Manual calling of plotly related function
# - data has to make sense for the plot

# %%
help(get_enrichment_plot_plotly)

# %% [markdown]
# Same settings as the automatic call above: lower bound of the odds ratio on a log
# x-axis, points colored by -log10(padj) and marker shapes by direction.

# %%
df["neg_log10_padj"] = -np.log10(df["padj"])

interactive_fig = get_enrichment_plot_plotly(
    # terms are ranked by the lower bound of the odds ratio, as in the automatic call
    df.sort_values(by=["direction", "odds_ratio_lower"], ascending=False),
    x="odds_ratio_lower",
    y="terms",
    group="direction",
    symbol="direction",
    size="foreground",
    hovering_cols=["odds_ratio", "odds_ratio_lower", "foreground", "pvalue", "padj"],
    color_continuous="neg_log10_padj",
    color_continuous_scale="Viridis_r",
    color_title="-log10(padj)",
    log_x=True,
    title="Control vs. 10 µm sulforaphane (manual)",
    x_title="'Lower bound of odds ratio (log scale)'",
    y_title="Enriched terms",
    width=790,
    height=500,
)
print(
    f"Interactive figure size (pixels): {interactive_fig.layout.width} x {interactive_fig.layout.height}"
)
# get rid of the left and right large margin
interactive_fig.update_layout(
    margin=dict(l=5, r=5),
)
interactive_fig

# %%
