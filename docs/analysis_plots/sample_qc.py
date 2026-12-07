# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.3
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Sample Quality Control Plots
#
# Plot the percentage of missing features and the median correlation of each sample
# with peers in its group. The panels share an x-axis based on zero-based row
# positions. To show a known acquisition sequence, sort the QC table before plotting.

# %%
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from acore.exploratory_analysis.qc import sample_qc

from vuecore.exploratory_analysis import (
    get_sample_qc_plot_interactive,
    get_sample_qc_plot_mpl,
    get_sample_qc_plot_plotly,
    get_sample_qc_plot_static,
)

# %% [markdown]
# ## Example data
#
# The [example CSV](https://raw.githubusercontent.com/Multiomics-Analytics-Group/vuecore/refs/heads/main/tests/data/sample_qc_data.csv) contains six synthetic log2 feature
# intensities for each study or pooled QC sample. `S-10` has an unusual profile.
# `S-07` has too few observed features to meet the default overlap requirement.

# %%
data_file = "../../tests/data/sample_qc_data.csv"
data_file_url = (
    "https://raw.githubusercontent.com/Multiomics-Analytics-Group/"
    "vuecore/refs/heads/main/tests/data/sample_qc_data.csv"
)
if not Path(data_file).exists():
    data_file = data_file_url

intensities = pd.read_csv(data_file, index_col="sample")
qc_results = sample_qc(intensities)
qc_results

# %% [markdown]
# ## Interactive figure
#
# Hover over a point to see its sample ID. Zooming along the x-axis updates both panels.

# %%
interactive_fig = get_sample_qc_plot_interactive(qc_results)
interactive_fig.show()

# %% [markdown]
# ## Static figure

# %%
static_fig = get_sample_qc_plot_static(qc_results)
plt.show()

# %% [markdown]
# ## Any per-sample metrics
#
# `get_sample_qc_plot_plotly` and `get_sample_qc_plot_mpl` plot any per-sample
# columns of a DataFrame, one panel per metric. Here the number of observed features
# is added and the samples are colored by group.

# %%
custom_metrics = qc_results.assign(observed=intensities.notna().sum(axis=1))
fig = get_sample_qc_plot_plotly(
    custom_metrics,
    metrics={"observed": "Observed features", "median_peer_r": "Median r"},
    group="group",
    colors={"QC": "black"},
)
fig.show()

# %%
fig = get_sample_qc_plot_mpl(
    custom_metrics,
    metrics=["observed", "missing_pct"],
    group="group",
)
plt.show()

# %% [markdown]
# ## API
#
# ```{eval-rst}
# .. autofunction:: vuecore.exploratory_analysis.get_sample_qc_plot_interactive
#    :no-index:
#
# .. autofunction:: vuecore.exploratory_analysis.get_sample_qc_plot_static
#    :no-index:
#
# .. autofunction:: vuecore.exploratory_analysis.get_sample_qc_plot_plotly
#    :no-index:
#
# .. autofunction:: vuecore.exploratory_analysis.get_sample_qc_plot_mpl
#    :no-index:
# ```

# %%
