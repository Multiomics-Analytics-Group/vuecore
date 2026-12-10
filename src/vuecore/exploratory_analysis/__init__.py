"""Sample-level quality control plots for exploratory analysis.

The acore-typed functions take the output of
``acore.exploratory_analysis.qc.sample_qc`` (`SampleQCSchema`); the ``*_plotly`` and
``*_mpl`` functions plot any per-sample metric columns of a DataFrame.
"""

from .interactive import get_sample_qc_plot as get_sample_qc_plot_interactive
from .interactive import get_sample_qc_plot_plotly
from .static import get_sample_qc_plot as get_sample_qc_plot_static
from .static import get_sample_qc_plot_mpl

__all__ = [
    "get_sample_qc_plot_interactive",
    "get_sample_qc_plot_mpl",
    "get_sample_qc_plot_plotly",
    "get_sample_qc_plot_static",
]
