## VueCore Documentation

<!-- https://myst-parser.readthedocs.io/en/latest/faq/index.html
#include-a-file-from-outside-the-docs-folder-like-readme-md -->

```{include} ./sections_readme/home_page.md
:relative-docs: docs
:relative-images:
```

```{toctree}
:maxdepth: 1
:caption: Overview

sections_readme/about
sections_readme/installation
sections_readme/execution
sections_readme/license
```

```{toctree}
:maxdepth: 1
:caption: Analysis Plots

analysis_plots/enrichment_analysis
analysis_plots/differential_regulation
analysis_plots/dimensionality_reduction
analysis_plots/sample_qc
```

```{toctree}
:maxdepth: 1
:caption: API Usage Examples

basic_plot_examples/scatter_plot
basic_plot_examples/line_plot
basic_plot_examples/bar_plot
basic_plot_examples/box_violin_plot
basic_plot_examples/histogram_plot
```

```{toctree}
:maxdepth: 2
:caption: API Reference
:hidden:

reference/vuecore
```

```{toctree}
:maxdepth: 1
:caption: Project Support

sections_readme/contributing
sections_readme/credits
sections_readme/contact
sections_readme/changelog
```

```{toctree}
:maxdepth: 1
:caption: Extra Materials
:hidden:

README.md
```
