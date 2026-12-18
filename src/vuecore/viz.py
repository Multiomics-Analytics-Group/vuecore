"""To be broken down into modules."""

import ast
import json
import math
import os
import warnings
from collections import defaultdict

import dash_cytoscape as cyto
import matplotlib.pyplot as plt
import networkx as nx
import nltk
import numpy as np
import pandas as pd
import plotly
import plotly.express as px
import plotly.figure_factory as FF
import plotly.graph_objs as go
import plotly.io as pio
import plotly.subplots as tools
import plotly.tools as tls
from acore import network_analysis, wgcna_analysis
from cyjupyter import Cytoscape
from dash import dash_table, dcc, html
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from networkx.readwrite import json_graph
from nltk.corpus import stopwords
from pyvis.network import Network as visnet
from scipy import stats
from scipy.spatial.distance import pdist, squareform
from scipy.stats import zscore
from webweb import Web
from wordcloud import STOPWORDS, WordCloud

from . import dendrogram, utils_old, wgcna
from .dimensionality_reduction import get_embedding_plot_interactive
from .linkers import get_clustergrammer_link
from .translate import hex2rgb, mpl_to_html_image

# matplotlib.use("Agg")


def getPlotTraces(
    data: pd.DataFrame,
    key: str = "full",
    type: str = "lines",
    div_factor: float = float(10 ^ 10000),
    horizontal: bool = False,
) -> list[go.Scattergl] | list[go.Bar] | str:
    """
    This function returns traces for different kinds of plots.

    :param data: Pandas DataFrame with one variable as data.index (i.e. 'x')
                 and all others as columns (i.e. 'y').
    :param str type: 'lines', 'scaled markers', 'bars'.
    :param float div_factor: relative size of the markers.
    :param bool horizontal: bar orientation.
    :return: list of traces.

    Example 1::

        result = getPlotTraces(data, key='full', type = 'lines', horizontal=False)

    Example 2::

        result = getPlotTraces(data, key='full', type = 'scaled markers',
                               div_factor=float(10^3000), horizontal=True)
    """
    if type == "lines":
        traces = [
            go.Scattergl(
                x=data.index, y=data[col], name=col + " " + key, mode="markers+lines"
            )
            for col in data.columns
        ]

    elif type == "scaled markers":
        traces = [
            go.Scattergl(
                x=data.index,
                y=data[col],
                name=col + " " + key,
                mode="markers",
                marker={"size": data[col].values / div_factor, "sizemode": "area"},
            )
            for col in data.columns
        ]

    elif type == "bars":
        traces = [
            go.Bar(x=data.index, y=data[col], orientation="v", name=col + " " + key)
            for col in data.columns
        ]
        if horizontal:
            traces = [
                go.Bar(x=data[col], y=data.index, orientation="h", name=col + " " + key)
                for col in data.columns
            ]

    else:
        return "Option not found"

    return traces


def get_markdown(
    text: str | list[str], args: dict[str, object] | None = None
) -> dcc.Markdown:
    """
    Converts a given text into a Dash Markdown component. It includes a syntax for things
    like bold text and italics, links, inline code snippets, lists, quotes, and more.

    For more information visit https://dash.plot.ly/dash-core-components/markdown.

    :param str text: markdown string (or array of strings) that adhreres to the CommonMark spec.
    :param dict args: dictionary with items from https://dash.plot.ly/dash-core-components/markdown.
    :return: dash Markdown component.
    """
    if args is None:
        args = {}
    mkdown = dcc.Markdown(text)

    return mkdown


def get_pieplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function plots a simple Pie plot.

    :param data: pandas DataFrame with values to plot as columns and labels as index.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **valueCol** (str) -- name of the column with the values to be plotted.
        * **textCol** (str) -- name of the column \
            containing information for the hoverinfo parameter.
        * **height** (str) -- height of the plot.
        * **width** (str) -- width of the plot.
    :return: Pieplot figure within the <div id="_dash-app-content">.
    """
    figure = {}
    figure["data"] = []
    figure["data"].append(
        go.Pie(
            labels=data.index,
            values=data[args["valueCol"]],
            hovertext=data[args["textCol"]],
            hoverinfo="label+text+percent",
        )
    )
    figure["layout"] = go.Layout(
        height=args["height"],
        width=args["width"],
        annotations=[
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ],
        template="plotly_white",
    )

    return dcc.Graph(id=identifier, figure=figure)


def get_distplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> list[dcc.Graph]:
    """

    :param data:
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **group** (str) -- name of the column containing the group.

    """
    df = data.copy()
    graphs = []

    df = df.set_index(args["group"])
    df = df.transpose()
    df = df.dropna()

    for i in df.index.unique():
        hist_data = []
        for c in df.columns.unique():
            hist_data.append(df.loc[i, c].values.tolist())
        group_labels = df.columns.unique().tolist()
        # Create distplot with custom bin_size
        fig = FF.create_distplot(
            hist_data, group_labels, bin_size=0.5, curve_type="normal"
        )
        fig["layout"].update(
            height=600,
            width=1000,
            title="Distribution plot " + i,
            annotations=[
                {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
            ],
            template="plotly_white",
        )
        graphs.append(dcc.Graph(id=identifier + "_" + i, figure=fig))

    return graphs


def get_boxplot_grid(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function plots a boxplot in a grid based on column values.

    :param data: pandas DataFrame with columns: 'x' values and 'y' values to plot,
                 'color' and 'facet' (color and facet can be the same).
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **title** (str) -- plot title.
        * **x** (str) -- name of column with x values.
        * **y** (str) -- name of column with y values.
        * **color** (str) -- name of column with colors
        * **facet** (str) -- name of column specifying grouping
        * **height** (str) -- plot height.
        * **width** (str) -- plot width.
    :return: boxplot figure within the <div id="_dash-app-content">.

    Example::

        result = get_boxplot_grid(data,
                                  identifier='Boxplot',
                                  args:{"title":"Boxplot",
                                       'x':'sample',
                                       'y':'identifier',
                                       'color':'group',
                                       'facet':'qc_class',
                                       'axis':'cols'}
                                )
    """
    fig = {}
    if "x" in args and "y" in args and "color" in args:
        if "axis" not in args:
            args["axis"] = "cols"
        if "facet" not in args:
            args["facet"] = None
        if "width" not in args:
            args["width"] = 2500
        if "title" not in args:
            args["title"] = "Boxplot"
        color_map = args.get("colors", {})

        if args["axis"] == "rows":
            fig = px.box(
                data,
                x=args["x"],
                y=args["y"],
                color=args["color"],
                color_discrete_map=color_map,
                points="all",
                facet_row=args["facet"],
                width=args["width"],
            )
        else:
            fig = px.box(
                data,
                x=args["x"],
                y=args["y"],
                color=args["color"],
                color_discrete_map=color_map,
                points="all",
                facet_col=args["facet"],
                width=args["width"],
            )
        fig.update_xaxes(type="category")
        fig.update_layout(
            annotations=[
                {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
            ],
            template="plotly_white",
        )
    else:
        fig = get_markdown(text="Missing arguments. Please, provide: x, y, color")

    return dcc.Graph(id=identifier, figure=fig)


def get_barplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function plots a simple barplot.

    :param data: pandas DataFrame with three columns:
                 'name' of the bars, 'x' values and 'y' values to plot.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **title** (str) -- plot title.
        * **x_title** (str) -- plot x axis title.
        * **y_title** (str) -- plot y axis title.
        * **height** (str) -- plot height.
        * **width** (str) -- plot width.
    :return: barplot figure within the <div id="_dash-app-content">.

    Example::

        result = get_barplot(data, identifier='barplot', args={'title':'Figure with Barplot'})
    """
    figure = {}
    figure["data"] = []
    if "title" not in args:
        args["title"] = "Barplot {} - {}".format(args["x"], args["y"])
    if "x_title" not in args:
        args["x_title"] = args["x"]
    if "y_title" not in args:
        args["y_title"] = args["y"]
    if "height" not in args:
        args["height"] = 600
    if "width" not in args:
        args["width"] = 600
    if "group" in args:
        for g in data[args["group"]].unique():
            color = None
            if "colors" in args and g in args["colors"]:
                color = args["colors"][g]
            errors = []
            if "errors" in args:
                errors = data.loc[data[args["group"]] == g, args["errors"]]

            if "orientation" in args:
                trace = go.Bar(
                    x=data.loc[data[args["group"]] == g, args["x"]],
                    y=data.loc[data[args["group"]] == g, args["y"]],
                    error_y={"type": "data", "array": errors},
                    name=g,
                    marker={"color": color},
                    orientation=args["orientation"],
                )
            else:
                trace = go.Bar(
                    x=data.loc[
                        data[args["group"]] == g, args["x"]
                    ],  # assign x as the dataframe column 'x'
                    y=data.loc[data[args["group"]] == g, args["y"]],
                    error_y={"type": "data", "array": errors},
                    name=g,
                    marker={"color": color},
                )
            figure["data"].append(trace)
    else:
        if "orientation" in args:
            figure["data"].append(
                go.Bar(
                    x=data[args["x"]],
                    y=data[args["y"]],
                    orientation=args["orientation"],
                )
            )
        else:
            figure["data"].append(
                go.Bar(
                    x=data[args["x"]],
                    y=data[args["y"]],
                )
            )
    figure["layout"] = go.Layout(
        title=args["title"],
        xaxis={"title": args["x_title"], "type": "category"},
        yaxis={"title": args["y_title"]},
        height=args["height"],
        width=args["width"],
        annotations=[
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ],
        template="plotly_white",
    )

    return dcc.Graph(id=identifier, figure=figure)


def get_histogram(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    Basic histogram figure allows facets cols and rows

    :param data: pandas dataframe with at least values to be plotted.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **x** (str) -- name of the column containing values to plot in the x axis.
        * **y** (str) -- name of the column containing values to plot in the y axis (if used).
        * **color** (str) -- name of the column that defines how the histogram is colored (if used).
        * **facet_row** (str) -- name of the column to be used as 'facet' row (if used).
        * **facet_col** (str) -- name of the column to be used as 'facet' column (if used).
        * **height** (int) -- height of the plot
        * **width** (int) -- width of the plot
        * **title** (str) -- plot title.
    :return: dash componenet with histogram figure

    Example::

        result = get_histogram(data,
                               identifier='histogram',
                               args={'x':'a',
                                     'color':'group',
                                     'facet_row':'sample',
                                     'title':'Facet Grid Plot'}
                            )
    """
    figure = None
    if "x" in args and args["x"] in data:
        if "y" not in args or args["y"] not in data:
            args["y"] = None
        if "color" not in args or args["color"] not in data:
            args["color"] = None
        if "facet_row" not in args or args["facet_row"] not in data:
            args["facet_row"] = None
        if "facet_col" not in args or args["facet_col"] not in data:
            args["facet_col"] = None
        if "height" not in args:
            args["height"] = 800
        if "width" not in args:
            args["width"] = None
        if "title" not in args:
            args["title"] = None

        figure = px.histogram(
            data,
            x=args["x"],
            y=args["y"],
            color=args["color"],
            facet_row=args["facet_row"],
            facet_col=args["facet_col"],
            height=args["height"],
            width=args["width"],
        )

    return dcc.Graph(id=identifier, figure=figure)


# ToDo
def get_facet_grid_plot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function plots a scatterplot matrix where we can plot one variable against another
    to form a regular scatter plot, and we can pick a third faceting variable
    to form panels along the columns to segment the data even further,
    forming a bunch of vertical panels.

    For more information visit https://plot.ly/python/facet-trellis/.

    :param data: pandas dataframe with format:
                 'group', 'name', 'type', and 'x' and 'y' values to be plotted.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **x** (str) -- name of the column containing values to plot in the x axis.
        * **y** (str) -- name of the column containing values to plot in the y axis.
        * **group** (str) -- name of the column containing the group.
        * **class** (str) -- name of the column to be used as 'facet' column.
        * **plot_type** (str) -- decides the type of plot to appear in the facet grid. \
                The options are 'scatter', 'scattergl', 'histogram', 'bar', and 'box'.
        * **title** (str) -- plot title.
    :return: facet grid figure within the <div id="_dash-app-content">.

    Example::

        result = get_facet_grid_plot(data,
                                     identifier='facet_grid',
                                     args={'x':'a',
                                           'y':'b',
                                           'group':'group',
                                           'class':'type',
                                           'plot_type':'bar',
                                           'title':'Facet Grid Plot'}
                                    )
    """
    figure = FF.create_facet_grid(
        data,
        x=args["x"],
        y=args["y"],
        marker={"opacity": 1.0},
        facet_col=args["class"],
        color_name=args["group"],
        color_is_cat=True,
        trace_type=args["plot_type"],
    )
    figure["layout"] = {
        "title": args["title"].title(),
        "paper_bgcolor": None,
        "legend": None,
        "annotations": [
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ],
        "template": "plotly_white",
    }

    return dcc.Graph(id=identifier, figure=figure)


def get_ranking_plot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    Creates abundance multiplots (one per sample group).

    :param data: long-format pandas dataframe with group as index,
                 'name' (protein identifiers) and 'y' (LFQ intensities) as columns.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below
    :Arguments:
        * **group** (str) -- name of the column containing the group.
        * **index** (bool) -- set to True when multi samples per group. \
            Calculates the mean intensity for each protein in each group.
        * **x_title** (str) -- title of plot x axis.
        * **y_title** (str) -- title of plot y axis.
        * **title** (str) -- plot title.
        * **width** (int) -- plot width.
        * **height** (int) -- plot height.
        * **annotations** (dict, optional) -- dictionary where data points names are \
            the keys and descriptions are the values.
    :return: multi abundance plot figure within the <div id="_dash-app-content">.

    Example::

        result = get_ranking_plot(data,
                                  identifier='ranking',
                                  args={'group':'group',
                                        'index':'',
                                        'x_title':'x_axis',
                                        'y_title':'y_axis',
                                        'title':'Ranking Plot',
                                        'width':100,
                                        'height':150,
                                        'annotations':{
                                            'GPT~P24298': 'liver disease',
                                            'CP~P00450': 'Wilson disease'}
                                        }
                                )
    """
    # data['y'] = data['y'].rpow(2)
    # data['y'] = np.log10(data['y'])

    num_cols = 3
    fig = {}
    layouts = []
    if args.get("index"):
        num_groups = len(data.index.unique())
        num_rows = math.ceil(num_groups / num_cols)
        fig = tools.make_subplots(
            rows=num_rows, cols=num_cols, shared_yaxes=True, print_grid=False
        )
        r = 1
        c = 1
        range_y = [data["y"].min(), data["y"].max() + 1]
        for i, index in enumerate(data.index.unique(), start=1):
            gdata = (
                data.loc[index, :]
                .dropna()
                .groupby("name", as_index=False)
                .mean()
                .sort_values(by="y", ascending=False)
            )
            gdata = gdata.reset_index().reset_index()
            cols = ["x", "group", "name", "y"]
            cols.extend(gdata.columns[4:])
            gdata.columns = cols
            if "colors" in args:
                gdata["colors"] = args["colors"][index]

            gfig = get_simple_scatterplot(gdata, identifier + "_" + str(index), args)
            trace = gfig.figure["data"].pop()
            glayout = gfig.figure["layout"]["annotations"]

            for _l in glayout:
                nlayout = {
                    "x": _l.x,
                    "y": _l.y,
                    "xref": "x" + str(i),
                    "yref": "y" + str(i),
                    "text": _l.text,
                    "showarrow": True,
                    "ax": _l.ax,
                    "ay": _l.ay,
                    "font": _l.font,
                    "align": "center",
                    "arrowhead": 1,
                    "arrowsize": 1,
                    "arrowwidth": 1,
                    "arrowcolor": "#636363",
                }
                layouts.append(nlayout)
            trace.name = index
            fig.append_trace(trace, r, c)

            if c >= num_cols:
                r += 1
                c = 1
            else:
                c += 1
        fig["layout"].update(
            {
                "height": args["height"],
                "width": args["width"],
                "title": args["title"],
                "xaxis": {"title": args["x_title"], "autorange": True},
                "yaxis": {"title": args["y_title"], "range": range_y},
                "template": "plotly_white",
            }
        )
        [
            fig["layout"][e].update(range=range_y)
            for e in fig["layout"]
            if e[0:5] == "yaxis"
        ]
        fig["layout"].annotations = [
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ] + layouts
    else:
        if "group" in args:
            identifier = identifier + f"_{args['group']}"
        # ! get_simple_scatterplot does not use identifier...
        fig = get_simple_scatterplot(data, identifier, args).figure

    return dcc.Graph(id=identifier, figure=fig)


def get_scatterplot_matrix(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> go.Figure | dict[str, object]:
    """
    This function pltos a multi scatterplot (one for each unique element in args['group']).

    :param data: pandas dataframe with four columns: 'name' of the data points,
                 'x' and 'y' values to plot, and 'group' they belong to.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below
    :Arguments:
        * **group** (str) -- name of the column containing the group.
        * **title** (str) -- plot title.
        * **x_title** (str) -- plot x axis title.
        * **y_title** (str) -- plot y axis title.
        * **height** (int) -- plot height.
        * **width** (int) -- plot width.
        * **annotations** (dict, optional) -- dictionary where data points names are \
                                              the keys and descriptions are the values.
    :return: multi scatterplot figure within the <div id="_dash-app-content">.

    Example::

        result = get_scatterplot_matrix(data,
                                        identifier='scatter matrix',
                                        args={'group':'group',
                                              'title':'Scatter Plot Matrix',
                                              'x_title':'x_axis',
                                              'y_title':'y_axis',
                                              'height':100,
                                              'width':100,
                                              'annotations':{
                                                  'GPT~P24298': 'liver disease',
                                                  'CP~P00450': 'Wilson disease'}
                                                }
                                        )
    """
    num_cols = 3
    fig = {}
    if "group" in args and args["group"] in data.columns:
        group = args["group"]
        num_groups = len(data[group].unique())
        num_rows = math.ceil(num_groups / num_cols)
        if "colors" not in data.columns and "colors" in args:
            data["colors"] = [args["colors"].get(g, "#999999") for g in data[group]]

        fig = tools.make_subplots(
            rows=num_rows, cols=num_cols, shared_yaxes=True, print_grid=False
        )
        r = 1
        c = 1
        range_y = None
        if pd.api.types.is_numeric_dtype(data["y"]):
            range_y = [data["y"].min(), data["y"].max() + 1]

        for g in data[group].unique():
            gdata = data[data[group] == g].dropna()
            gfig = get_simple_scatterplot(gdata, identifier + "_" + str(g), args)
            trace = gfig["data"].pop()
            trace.name = g
            fig.append_trace(trace, r, c)

            if c >= num_cols:
                r += 1
                c = 1
            else:
                c += 1

        fig["layout"].update(
            {
                "height": args["height"],
                "width": args["width"],
                "title": args["title"],
                "xaxis": {"title": args["x_title"], "autorange": True},
                "yaxis": {"title": args["y_title"], "range": range_y},
                "template": "plotly_white",
            }
        )

        fig["layout"].annotations = [
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ]

    return fig


def get_simple_scatterplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dict[str, object]:
    """
    Plots a simple scatterplot with the possibility of including in-plot annotations of data points.

    :param data: long-format pandas dataframe with columns: 'x' (ranking position),
                 'group' (original dataframe position), 'name' (protein identifier),
                 'y' (LFQ intensity), 'symbol' (data point shape) and 'size' (data point size).
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **annotations** (dict) -- dictionary where data points names are \
                                    the keys and descriptions are the values.
        * **title** (str) -- plot title.
        * **x_title** (str) -- plot x axis title.
        * **y_title** (str) -- plot y axis title.
        * **height** (int) -- plot height.
        * **width** (int) -- plot width.
    :return: annotated scatterplot figure within the <div id="_dash-app-content">.

    Example::

        result = get_simple_scatterplot(data,
                                        identifier='scatter plot',
                                        args={'annotations':{'GPT~P24298': 'liver disease',
                                                             'CP~P00450': 'Wilson disease'}',
                                              'title':'Scatter Plot',
                                              'x_title':'x_axis',
                                              'y_title':'y_axis',
                                              'height':100,
                                              'width':100}
                                        )
    """
    figure = {}
    m = {"size": 15, "line": {"width": 0.5, "color": "grey"}}
    text = data.name
    if "colors" in data.columns:
        m.update({"color": data["colors"].tolist()})
    elif "colors" in args:
        m.update({"color": args["colors"]})
    if "size" in data.columns:
        m.update({"size": data["size"].tolist()})
    if "symbol" in data.columns:
        m.update({"symbol": data["symbol"].tolist()})

    annots = []
    if "annotations" in args:
        for index, row in data.iterrows():
            name = str(row["name"]).split(" ")[0]
            if name in args["annotations"]:
                annots.append(
                    {
                        "x": row["x"],
                        "y": row["y"],
                        "xref": "x",
                        "yref": "y",
                        "text": name,
                        "showarrow": False,
                        "ax": 55,
                        "ay": -1,
                        "font": {"size": 8},
                    }
                )
    figure["data"] = [
        go.Scattergl(
            x=data.x,
            y=data.y,
            text=text,
            mode="markers",
            opacity=0.7,
            marker=m,
        )
    ]

    figure["layout"] = go.Layout(
        title=args["title"],
        xaxis={"title": args["x_title"]},
        yaxis={"title": args["y_title"]},
        # margin={'l': 40, 'b': 40, 't': 30, 'r': 10},
        legend={"x": 0, "y": 1},
        hovermode="closest",
        height=args["height"],
        width=args["width"],
        annotations=annots
        + [{"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}],
        showlegend=False,
        template="plotly_white",
    )

    return figure


def get_scatterplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> go.Figure:
    """
    This function plots a simple Scatterplot.

    :param data: is a Pandas DataFrame with four columns: "name", x values and y values
                 (provided as variables) to plot.
    :param str identifier: is the id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **title** (str) -- title of the figure.
        * **x** (str) -- column in dataframe with values for x
        * **y** (str) -- column in dataframe with values for y
        * **group** (str) -- column in dataframe with the groups - translates into colors \
                             (default None)
        * **hovering_cols** (list) -- list of columns in dataframe that will be shown when \
                                      hovering over a dot
        * **size**  (str) -- column in dataframe that contains the size of the dots (default None)
        * **trendline** (bool) -- whether or not to draw a trendline
        * **text** (str) -- column in dataframe that contains the values shown for each dot
        * **x_title** (str) -- plot x axis title.
        * **y_title** (str) -- plot y axis title.
        * **height** (int) -- plot height.
        * **width** (int) -- plot width.
        * **colors** (dict) -- dictionary with colors to be used for each group
    :return: scatterplot figure within the <div id="_dash-app-content">.

    Example::

        result = get_scatterplot(data,
                                 identifier='scatter plot',
                                 args={'title':'Scatter Plot',
                                        'x_title':'x_axis',
                                        'y_title':'y_axis',
                                        'height':100,
                                        'width':100}
                                )
    """
    annotation = []
    title = "Scatter plot"
    x_title = "x"
    y_title = "y"
    height = 800
    width = 800
    size = None
    symbol = None
    x = "x"
    y = "y"
    trendline = None
    group = None
    text = None
    if "x" in args:
        x = args["x"]
    if "y" in args:
        y = args["y"]
    if "group" in args:
        group = args["group"]
    if "hovering_cols" in args:
        annotation = args["hovering_cols"]
    if "title" in args:
        title = args["title"]
    if "x_title" in args:
        x_title = args["x_title"]
    if "y_title" in args:
        y_title = args["y_title"]
    if "height" in args:
        height = args["height"]
    if "width" in args:
        width = args["width"]
    if "size" in args:
        size = args["size"]
    if "symbol" in args:
        symbol = args["symbol"]
    if "trendline" in args:
        trendline = args["trendline"]
    if "text" in args:
        text = args["text"]

    if "colors" in args and isinstance(args["colors"], dict):
        figure = px.scatter(
            data,
            x=x,
            y=y,
            color=group,
            color_discrete_map=args["colors"],
            hover_data=annotation,
            size=size,
            symbol=symbol,
            trendline=trendline,
            text=text,
        )
    elif args.get("density"):
        color = get_density(data[x], data[y])
        figure = px.scatter(
            data,
            x=x,
            y=y,
            color=color,
            hover_data=annotation,
            size=size,
            symbol=symbol,
            trendline=trendline,
            text=text,
        )
    else:
        figure = px.scatter(
            data,
            x=x,
            y=y,
            color=group,
            hover_data=annotation,
            size=size,
            symbol=symbol,
            trendline=trendline,
            text=text,
        )

    figure.update_traces(
        marker={
            "size": 14,
            "opacity": 0.7,
            "line": {"width": 0.5, "color": "DarkSlateGrey"},
        },
        selector={"mode": "markers"},
    )
    figure["layout"] = go.Layout(
        title=title,
        xaxis={"title": x_title},
        yaxis={"title": y_title},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.0,
            "xanchor": "right",
            "x": 1,
        },
        hovermode="closest",
        height=height,
        width=width,
        annotations=[
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ],
        template="plotly_white",
    )

    return figure


def get_density(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Get kernal density estimate for each (x, y) point."""
    values = np.vstack([x, y])
    kernel = stats.gaussian_kde(values)
    density = kernel(values)

    return density


def get_volcanoplot(
    results: dict[tuple[str, str], dict[str, object]], args: dict[str, object]
) -> list[dcc.Graph]:
    """
    This function plots volcano plots for each internal dictionary in a nested dictionary.

    :param dict[dict] results: nested dictionary with pairwise group comparisons as keys and
                                internal dictionaries containing 'x' (log2FC values),
                                'y' (-log10 p-values), 'text', 'color',
                                'pvalue' and 'annotations' (number of hits to be highlighted).
    :param dict args: see below.
    :Arguments:
        * **fc** (float) -- fold change threshold.
        * **range_x** (list) -- list with minimum and maximum values for x axis.
        * **range_y** (list) -- list with minimum and maximum values for y axis.
        * **x_title** (str) -- plot x axis title.
        * **y_title** (str) -- plot y axis title.
        * **colorscale** (str) -- string for predefined plotly colorscales or dict containing \
                                    one or more of the keys listed in \
                                    https://plot.ly/python/reference/#layout-colorscale.
        * **showscale** (bool) -- determines whether or not a colorbar is displayed for a trace.
        * **marker_size** (int) -- sets the marker size (in px).
    :return: list of volcano plot figures within the <div id="_dash-app-content">.

    Example::

        result = get_volcanoplot(results,
                                 args={'fc':2.0,
                                       'range_x':[0, 1],
                                       'range_y':[-1, 1],
                                       'x_title':'x_axis',
                                       'y_title':'y_title',
                                       'colorscale':'Blues',
                                       'showscale':True, 'marker_size':7}
                                )
    """
    figures = []
    for (identifier, title), result in results.items():
        figure = {"data": [], "layout": None}
        if "range_x" not in args:
            range_x = [
                -max(abs(result["x"])) - 0.1,
                max(abs(result["x"])) + 0.1,
            ]  # if symmetric_x else []
        else:
            range_x = args["range_x"]
        if "range_y" not in args:
            range_y = [0, max(abs(result["y"])) + 1.0]
        else:
            range_y = args["range_y"]
        traces = [
            go.Scatter(
                x=result["x"],
                y=result["y"],
                mode="markers",
                text=result["text"],
                hoverinfo="text",
                marker={
                    "color": result["color"],
                    "colorscale": args["colorscale"],
                    "showscale": args["showscale"],
                    "size": args["marker_size"],
                    "line": {"color": result["color"], "width": 2},
                },
            )
        ]
        shapes = []
        if ("is_samr" in result and not result["is_samr"]) or "is_samr" not in result:
            shapes = [
                {
                    "type": "line",
                    "x0": np.log2(args["fc"]),
                    "y0": 0,
                    "x1": np.log2(args["fc"]),
                    "y1": range_y[1],
                    "line": {"color": "grey", "width": 2, "dash": "dashdot"},
                },
                {
                    "type": "line",
                    "x0": -np.log2(args["fc"]),
                    "y0": 0,
                    "x1": -np.log2(args["fc"]),
                    "y1": range_y[1],
                    "line": {"color": "grey", "width": 2, "dash": "dashdot"},
                },
                {
                    "type": "line",
                    "x0": -max(abs(result["x"])) - 0.1,
                    "y0": result["pvalue"],
                    "x1": max(abs(result["x"])) + 0.1,
                    "y1": result["pvalue"],
                    "line": {"color": "grey", "width": 1, "dash": "dashdot"},
                },
            ]
            # traces.append(go.Scattergl(x=result['upfc'][0], y=result['upfc'][1]))
            # traces.append(go.Scattergl(x=result['downfc'][0], y=result['downfc'][1]))

        figure["data"] = traces
        figure["layout"] = go.Layout(
            title=title,
            xaxis={"title": args["x_title"], "range": range_x},
            yaxis={"title": args["y_title"], "range": range_y},
            hovermode="closest",
            shapes=shapes,
            width=950,
            height=1050,
            annotations=result["annotations"]
            + [{"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}],
            template="plotly_white",
            showlegend=False,
        )

        figures.append(dcc.Graph(id=identifier, figure=figure))
    return figures


def run_volcano(
    data: pd.DataFrame,
    identifier: str,
    args: dict[str, object] | None = None,
) -> list[dcc.Graph]:
    """
    This function parsers the regulation data from statistical tests and
    creates volcano plots for all distinct group comparisons.
    Significant hits with lowest adjusted p-values are highlighed.

    :param data: pandas dataframe with format:
                    'identifier', 'group1', 'group2', 'mean(group1',
                    'mean(group2)', 'log2FC', 'std_error', 'tail',
                    't-statistics', 'padj_THSD',
                    'effsize', 'efftype', 'FC', 'rejected',
                    'F-statistics', 'pvalue', 'padj', 'correction', '-log10 pvalue' and 'Method'.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **alpha** (float) -- adjusted p-value threshold for significant hits.
        * **fc** (float) -- fold change threshold.
        * **colorscale** (str or dict) -- name of predefined plotly colorscale or dictionary \
            containing one or more of the keys listed in \
            https://plot.ly/python/reference/#layout-colorscale.
        * **showscale** (bool) -- determines whether or not a colorbar is displayed for a trace.
        * **marker_size** (int) -- sets the marker size (in px).
        * **x_title** (str) -- plot x axis title.
        * **y_title** (str) -- plot y axis title.
        * **num_annotations** (int) -- number of hits to be highlighted (if num_annotations = 10,\
            highlights 10 hits with lowest significant adjusted p-value).
    :return: list of volcano plot figures within the <div id="_dash-app-content">.

    Example::

        result = run_volcano(data,
                             identifier='volvano data',
                             args={'alpha':0.05,
                                   'fc':2.0,
                                   'colorscale':'Blues',
                                   'showscale':False,
                                   'marker_size':6,
                                   'x_title':'log2FC',
                                   'y_title':'-log10(pvalue)',
                                   'num_annotations':10}
                            )
    """
    # Loop through signature
    if args is None:
        args = {
            "alpha": 0.05,
            "fc": 2,
            "colorscale": "Blues",
            "showscale": False,
            "marker_size": 8,
            "x_title": "log2FC",
            "y_title": "-log10(pvalue)",
            "num_annotations": 10,
            "annotate_list": [],
        }
    volcano_plot_results = {}
    grouping = data.groupby(["group1", "group2"])

    for group in grouping.groups:
        signature = grouping.get_group(group)
        color = []
        color_dict = {}
        line_colors = []
        text = []
        annotations = []
        num_annotations = args.get("num_annotations", 10)
        gidentifier = identifier + "_".join(map(str, group))
        title = "Comparison: " + str(group[0]) + " vs " + str(group[1])
        # sig_pval = False # ! not used
        padj_col = "padj"
        pval_col = "pvalue"
        is_samr = "s0" in signature
        if "posthoc padj" in signature:
            padj_col = "posthoc padj"
            pval_col = "posthoc pvalue"
            signature = signature.sort_values(by="posthoc padj", ascending=True)
        elif "padj" in signature:
            signature = signature.sort_values(by="padj", ascending=True)

        signature = signature.reindex(
            signature["log2FC"].abs().sort_values(ascending=False).index
        )

        pvals = []
        for index, row in signature.iterrows():
            # Text
            text.append(
                "<b>"
                + str(row["identifier"])
                + ": "
                + str(index)
                + "<br>Comparison: "
                + str(row["group1"])
                + " vs "
                + str(row["group2"])
                + "<br>log2FC = "
                + str(round(row["log2FC"], ndigits=2))
                + "<br>p = "
                + f"{row[pval_col]:.2e}"
                + "<br>FDR = "
                + f"{row[padj_col]:.2e}"
            )

            # Color
            if row[padj_col] < args["alpha"]:
                pvals.append(row["-log10 pvalue"])
                # sig_pval = True # ! not used
                if row["log2FC"] <= -np.log2(args["fc"]):
                    annotations.append(
                        {
                            "x": row["log2FC"],
                            "y": row["-log10 pvalue"],
                            "xref": "x",
                            "yref": "y",
                            "text": str(row["identifier"]),
                            "showarrow": False,
                            "ax": 0,
                            "ay": -10,
                            "font": {"color": "#2c7bb6", "size": 13},
                        }
                    )
                    color.append("rgba(44, 123, 182, 0.7)")
                    color_dict[row["identifier"]] = "#2c7bb6"
                    line_colors.append("#2c7bb6")
                elif row["log2FC"] >= np.log2(args["fc"]):
                    annotations.append(
                        {
                            "x": row["log2FC"],
                            "y": row["-log10 pvalue"],
                            "xref": "x",
                            "yref": "y",
                            "text": str(row["identifier"]),
                            "showarrow": False,
                            "ax": 0,
                            "ay": -10,
                            "font": {"color": "#d7191c", "size": 13},
                        }
                    )
                    color.append("rgba(215, 25, 28, 0.7)")
                    color_dict[row["identifier"]] = "#d7191c"
                    line_colors.append("#d7191c")
                elif row["log2FC"] < 0.0:
                    color.append("rgba(171, 217, 233, 0.5)")
                    color_dict[row["identifier"]] = "#abd9e9"
                    line_colors.append("#abd9e9")
                elif row["log2FC"] > 0.0:
                    color.append("rgba(253, 174, 97, 0.5)")
                    color_dict[row["identifier"]] = "#fdae61"
                    line_colors.append("#fdae61")
                else:
                    color.append("rgba(153, 153, 153, 0.3)")
                    color_dict[row["identifier"]] = "#999999"
                    line_colors.append("#999999")
            else:
                color.append("rgba(153, 153, 153, 0.3)")
                line_colors.append("#999999")

        if "annotate_list" in args and len(args["annotate_list"]) > 0:
            annotations = []
            hits = args["annotate_list"]
            selected = signature[signature["identifier"].isin(hits)]
            for index, row in selected.iterrows():
                annotations.append(
                    {
                        "x": row["log2FC"],
                        "y": row["-log10 pvalue"],
                        "xref": "x",
                        "yref": "y",
                        "text": str(row["identifier"]),
                        "showarrow": False,
                        "ax": 0,
                        "ay": -10,
                        "font": {"color": color_dict[row["identifier"]], "size": 12},
                    }
                )

        num_annotations = min(num_annotations, len(annotations))

        if len(pvals) > 0:
            pvals.sort()
            min_pval_sign = pvals[0]
        else:
            min_pval_sign = 0

        volcano_plot_results[(gidentifier, title)] = {
            "x": signature["log2FC"].values,
            "y": signature["-log10 pvalue"].values,
            "text": text,
            "color": color,
            "line_color": line_colors,
            "pvalue": min_pval_sign,
            "is_samr": is_samr,
            "annotations": annotations[0:num_annotations],
        }

    figures = get_volcanoplot(volcano_plot_results, args)

    return figures


def get_heatmapplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function plots a simple Heatmap.

    :param data: is a Pandas DataFrame with the shape of the heatmap where index corresponds to rows
        and column names corresponds to columns,
        values in the heatmap corresponds to the row values.
    :param str identifier: is the id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **format** (str) -- defines the format of the input dataframe.
        * **source** (str) -- name of the column containing the source.
        * **target** (str) -- name of the column containing the target.
        * **values** (str) -- name of the column containing the values to be plotted.
        * **title** (str) -- title of the figure.
    :return: heatmap figure within the <div id="_dash-app-content">.

    Example::

        result = get_heatmapplot(data,
                                identifier='heatmap',
                                args={'format':'edgelist',
                                      'source':'node1',
                                      'target':'node2',
                                      'values':'score',
                                      'title':'Heatmap Plot'})
    """
    df = data.copy()
    if args["format"] == "edgelist":
        df = df.set_index(args["source"])
        df = df.pivot_table(
            values=args["values"],
            index=df.index,
            columns=args["target"],
            aggfunc="first",
        )
        df = df.fillna(0)
    figure = {}
    figure["data"] = []
    figure["layout"] = {
        "title": args["title"],
        "height": 500,
        "width": 700,
        "annotations": [
            {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
        ],
        "template": "plotly_white",
    }
    figure["data"].append(
        go.Heatmap(z=df.values.tolist(), x=list(df.columns), y=list(df.index))
    )

    return dcc.Graph(id=identifier, figure=figure)


def get_complex_heatmapplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    df = data.copy()

    figure = {"data": [], "layout": {}}
    if args["format"] == "edgelist":
        df = df.set_index(args["source"])
        df = df.pivot_table(
            values=args["values"],
            index=df.index,
            columns=args["target"],
            aggfunc="first",
        )
        df = df.fillna(0)
    dendro_up = FF.create_dendrogram(df.values, orientation="bottom", labels=df.columns)
    for i in range(len(dendro_up["data"])):
        dendro_up["data"][i]["yaxis"] = "y2"

    dendro_side = FF.create_dendrogram(df.values, orientation="right")
    for i in range(len(dendro_side["data"])):
        dendro_side["data"][i]["xaxis"] = "x2"

    figure["data"].extend(dendro_up["data"])
    figure["data"].extend(dendro_side["data"])

    if args["dist"]:
        data_dist = pdist(df.values)
        heat_data = squareform(data_dist)
    else:
        heat_data = df.values

    dendro_leaves = dendro_side["layout"]["yaxis"]["ticktext"]
    dendro_leaves = list(map(int, dendro_leaves))
    heat_data = heat_data[dendro_leaves, :]
    heat_data = heat_data[:, dendro_leaves]

    heatmap = [
        go.Heatmap(
            x=dendro_leaves,
            y=dendro_leaves,
            z=heat_data,
            colorscale="YlOrRd",
            reversescale=True,
        )
    ]

    heatmap[0]["x"] = dendro_up["layout"]["xaxis"]["tickvals"]
    heatmap[0]["y"] = dendro_side["layout"]["yaxis"]["tickvals"]
    figure["data"].extend(heatmap)

    figure["layout"] = dendro_up["layout"]

    figure["layout"].update(
        {
            "width": 800,
            "height": 800,
            "showlegend": False,
            "hovermode": "closest",
            "template": "plotly_white",
        }
    )
    figure["layout"]["xaxis"].update(
        {
            "domain": [0.15, 1],
            "mirror": False,
            "showgrid": False,
            "showline": False,
            "zeroline": False,
            "ticks": "",
        }
    )
    figure["layout"].update(
        {
            "xaxis2": {
                "domain": [0, 0.15],
                "mirror": False,
                "showgrid": False,
                "showline": False,
                "zeroline": False,
                "showticklabels": False,
                "ticks": "",
            }
        }
    )

    figure["layout"]["yaxis"].update(
        {
            "domain": [0, 0.85],
            "mirror": False,
            "showgrid": False,
            "showline": False,
            "zeroline": False,
            "showticklabels": False,
            "ticks": "",
        }
    )
    figure["layout"].update(
        {
            "yaxis2": {
                "domain": [0.825, 0.975],
                "mirror": False,
                "showgrid": False,
                "showline": False,
                "zeroline": False,
                "showticklabels": False,
                "ticks": "",
            },
            "annotations": [
                {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
            ],
        }
    )

    return dcc.Graph(
        id=identifier,
        figure=figure,
    )


def get_notebook_network_pyvis(
    graph: nx.Graph, args: dict[str, object] | None = None
) -> visnet:
    """
    This function converts a Networkx graph into a PyVis graph supporting Jupyter notebook embedding.

    :param graph graph: networkX graph.
    :param dict args: see below.
    :Arguments:
        * **height** (int) -- network canvas height.
        * **width** (int) -- network canvas width.
    :return: PyVis graph.

    Example::

        result = get_notebook_network_pyvis(graph, args={'height':100, 'width':100})
    """
    if args is None:
        args = {}
    if "width" not in args:
        args["width"] = 800
    if "height" not in args:
        args["height"] = 850
    notebook_net = visnet(args["width"], args["height"], notebook=True)
    notebook_net.barnes_hut(overlap=0.8)
    notebook_net.from_nx(graph)
    notebook_net.show_buttons(["nodes", "edges", "physics"])
    utils_old.generate_html(notebook_net)

    return notebook_net


def get_notebook_network_web(graph: nx.Graph, args: dict[str, object]) -> Web:
    """
    This function converts a networkX graph into a webweb interactive network in a browser.

    :param graph graph: networkX graph.
    :return: web network.
    """
    notebook_net = Web(nx.to_numpy_matrix(graph).tolist())
    notebook_net.display.scaleLinkWidth = True

    return notebook_net


def network_to_tables(
    graph: nx.Graph, source: str, target: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Creates the graph edge list and node list and returns them as separate Pandas DataFrames.

    :param graph: networkX graph used to construct the Pandas DataFrame.
    :return: two Pandas DataFrames.
    """
    edges_table = nx.to_pandas_edgelist(graph, source, target)
    nodes_table = (
        pd.DataFrame.from_dict(dict(graph.nodes(data=True))).transpose().reset_index()
    )

    return nodes_table, edges_table


def generate_configuration_tree(
    report_pipeline: dict[str, object], dataset_type: str
) -> html.Div | None:
    """
    This function retrieves the analysis pipeline from a dataset .yml file
    and creates a Cytoscape network, organized hierarchically.

    :param dict report_pipeline: dictionary with dataset type analysis and visualization pipeline
                                (conversion of .yml files to python dictionary).
    :param str dataset_type: type of dataset
                            ('clinical', 'proteomics', 'DNAseq', 'RNAseq', 'multiomics').
    :return: new Dash div with title and Cytoscape network, summarizing analysis pipeline.
    """
    nodes = []
    edges = []
    args = {}
    conf_plot = None
    if len(report_pipeline) >= 1:
        root = dataset_type.title() + " default analysis pipeline"
        nodes.append({"data": {"id": 0, "label": root}, "classes": "root"})
        i = 0
        for section, subsections in report_pipeline.items():
            if section == "args":
                continue
            nodes.append(
                {"data": {"id": i + 1, "label": section.title()}, "classes": "section"}
            )
            edges.append({"data": {"source": 0, "target": i + 1}})
            i += 1
            k = i
            for subsection in subsections:
                nodes.append(
                    {
                        "data": {"id": i + 1, "label": subsection.title()},
                        "classes": "subsection",
                    }
                )
                edges.append({"data": {"source": k, "target": i + 1}})
                i += 1
                j = i
                conf = subsections[subsection]
                data_names = conf["data"]
                analysis_types = conf["analyses"]
                arguments = conf["args"]
                if isinstance(data_names, dict):
                    for d in data_names:
                        nodes.append(
                            {
                                "data": {"id": i + 1, "label": d + ":" + data_names[d]},
                                "classes": "data",
                            }
                        )
                        edges.append({"data": {"source": j, "target": i + 1}})
                        i += 1
                else:
                    nodes.append(
                        {"data": {"id": i + 1, "label": data_names}, "classes": "data"}
                    )
                    edges.append({"data": {"source": j, "target": i + 1}})
                    i += 1
                for at in analysis_types:
                    nodes.append(
                        {"data": {"id": i + 1, "label": at}, "classes": "analysis"}
                    )
                    edges.append({"data": {"source": j, "target": i + 1}})
                    i += 1
                    f = i
                if len(analysis_types):
                    for a in arguments:
                        nodes.append(
                            {
                                "data": {
                                    "id": i + 1,
                                    "label": a + ":" + str(arguments[a]),
                                },
                                "classes": "argument",
                            }
                        )
                        edges.append({"data": {"source": f, "target": i + 1}})
                        i += 1
        config_stylesheet = [
            # Group selectors
            {"selector": "node", "style": {"content": "data(label)"}},
            # Class selectors
            {
                "selector": ".root",
                "style": {
                    "background-color": "#66c2a5",
                    "line-color": "black",
                    "font-size": "14",
                },
            },
            {
                "selector": ".section",
                "style": {
                    "background-color": "#a6cee3",
                    "line-color": "black",
                    "font-size": "12",
                },
            },
            {
                "selector": ".subsection",
                "style": {
                    "background-color": "#1f78b4",
                    "line-color": "black",
                    "font-size": "12",
                },
            },
            {
                "selector": ".data",
                "style": {
                    "background-color": "#b2df8a",
                    "line-color": "black",
                    "font-size": "12",
                },
            },
            {
                "selector": ".analysis",
                "style": {
                    "background-color": "#33a02c",
                    "line-color": "black",
                    "font-size": "12",
                },
            },
            {
                "selector": ".argument",
                "style": {
                    "background-color": "#fb9a99",
                    "line-color": "black",
                    "font-size": "12",
                },
            },
        ]
        net = []
        net.extend(nodes)
        net.extend(edges)
        args["stylesheet"] = config_stylesheet
        args["title"] = "Analysis Pipeline"
        args["layout"] = {"name": "breadthfirst", "roots": "#0"}
        # args['mouseover_node'] = {}
        conf_plot = get_cytoscape_network(net, dataset_type, args)

    return conf_plot


def get_network(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dict[str, object] | None:
    """
    This function filters an input dataframe based on a threshold score and builds a cytoscape network. For more information on \
    'node_size' parameter, visit https://networkx.github.io/documentation/networkx-1.10/reference/generated/networkx.algorithms.centrality.betweenness_centrality.html and \
    https://networkx.github.io/documentation/networkx-1.10/reference/generated/networkx.algorithms.centrality.eigenvector_centrality_numpy.html.

    :param data: long-format pandas dataframe with at least three columns: source node, target node and value (e.g. weight, score).
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **source** (str) -- name of the column containing the source.
        * **target** (str) -- name of the column containing the target.
        * **cutoff** (float) -- value threshold for network building.
        * **cutoff_abs** (bool) -- if True will take both positive and negative sides of the cutoff value.
        * **values** (str) -- name of the column containing the values to be plotted.
        * **node_size** (str) -- method used to determine node radius ('betweenness', 'ev_centrality', 'degree').
        * **title** (str) -- plot title.
        * **color_weight** (bool) -- if True, edges in network are colored red if score > 0 and blue if score < 0.
    :return: dictionary with the network in multiple formats: jupyetr-notebook compatible, web brower compatibles, data table, and json.

    Example::

        result = get_network(data, identifier='network', args={'source':'node1', 'target':'node2', 'cutoff':0.5, 'cutoff_abs':True, 'values':'weight', \
                            'node_size':'degree', 'title':'Network Figure', 'color_weight': True})
    """
    net = None
    if "cutoff_abs" not in args:
        args["cutoff_abs"] = False

    if "title" not in args:
        args["title"] = identifier

    if not data.empty and utils_old.check_columns(
        data, cols=[args["source"], args["target"]]
    ):
        if "values" not in args:
            args["values"] = "width"
            data[args["values"]] = 1

        if "cutoff" in args:
            if args["cutoff_abs"]:
                data = data[np.abs(data[args["values"]]) >= args["cutoff"]]
            else:
                data = data[data[args["values"]] >= args["cutoff"]]

        if not data.empty:
            data[args["source"]] = [
                str(n).replace("'", "") for n in data[args["source"]]
            ]
            data[args["target"]] = [
                str(n).replace("'", "") for n in data[args["target"]]
            ]

            data = data.rename(index=str, columns={args["values"]: "width"})
            data["width"] = data["width"].fillna(1.0)
            data = data.fillna("null")
            data.columns = [c.replace("_", "") for c in data.columns]
            data["edgewidth"] = data["width"].apply(np.abs)
            min_edge_value = data["edgewidth"].min()
            max_edge_value = data["edgewidth"].max()
            if min_edge_value == max_edge_value:
                min_edge_value = 0.0
            graph = nx.from_pandas_edgelist(
                data, args["source"], args["target"], edge_attr=True
            )

            degrees = dict(graph.degree())
            nx.set_node_attributes(graph, degrees, "degree")
            betweenness = None
            ev_centrality = None
            if data.shape[0] < 150 and data.shape[0] > 5:
                try:
                    betweenness = nx.betweenness_centrality(graph, weight="width")
                    ev_centrality = nx.eigenvector_centrality_numpy(graph)
                    ev_centrality = {
                        k: f"{round(v, 3):.3f}" for k, v in ev_centrality.items()
                    }
                    nx.set_node_attributes(graph, betweenness, "betweenness")
                    nx.set_node_attributes(graph, ev_centrality, "eigenvector")
                except (nx.NetworkXException, ValueError) as e:
                    warnings.warn(
                        "Could not calculate betweenness/eigenvector centralities "
                        f"for the network with {data.shape[0]} edges, so these "
                        f"values are unavailable for node sizing: {e}",
                        stacklevel=2,
                    )

            min_node_size = 0
            max_node_size = 0
            if "node_size" not in args:
                args["node_size"] = "degree"

            if args["node_size"] == "betweenness" and betweenness is not None:
                min_node_size = min(betweenness.values())
                max_node_size = max(betweenness.values())
                nx.set_node_attributes(graph, betweenness, "radius")
            elif args["node_size"] == "ev_centrality" and ev_centrality is not None:
                min_node_size = min(ev_centrality.values())
                max_node_size = max(ev_centrality.values())
                nx.set_node_attributes(graph, ev_centrality, "radius")
            elif args["node_size"] == "degree" and len(degrees) > 0:
                min_node_size = min(degrees.values())
                max_node_size = max(degrees.values())
                nx.set_node_attributes(graph, degrees, "radius")

            clusters = network_analysis.get_network_communities(graph, args)
            col = utils_old.get_hex_colors(len(set(clusters.values())))
            colors = {n: col[clusters[n]] for n in clusters}
            nx.set_node_attributes(graph, colors, "color")
            nx.set_node_attributes(graph, clusters, "cluster")

            vis_graph = graph
            limit = 500
            if "limit" in args:
                limit = args["limit"]
            if limit is not None and len(vis_graph.edges()) > 500:
                max_nodes = 150
                cluster_members = defaultdict(list)
                cluster_nums = {}
                for n in clusters:
                    if clusters[n] not in cluster_nums:
                        cluster_nums[clusters[n]] = 0
                    cluster_members[clusters[n]].append(n)
                    cluster_nums[clusters[n]] += 1
                valid_clusters = [
                    c for c, n in sorted(cluster_nums.items(), key=lambda x: x[1])
                ]
                valid_nodes = []
                for c in valid_clusters:
                    valid_nodes.extend(cluster_members[c])
                    if len(valid_nodes) >= max_nodes:
                        valid_nodes = valid_nodes[0:max_nodes]
                        break
                vis_graph = vis_graph.subgraph(valid_nodes)

            nodes_table, edges_table = network_to_tables(
                graph, source=args["source"], target=args["target"]
            )
            nodes_fig_table = get_table(
                nodes_table,
                identifier=identifier + "_nodes_table",
                args={"title": args["title"] + " nodes table"},
            )
            edges_fig_table = get_table(
                edges_table,
                identifier=identifier + "_edges_table",
                args={"title": args["title"] + " edges table"},
            )

            stylesheet, layout = get_network_style(colors, args["color_weight"])
            stylesheet.append(
                {
                    "selector": "edge",
                    "style": {
                        "width": "mapData(edgewidth,"
                        + str(min_edge_value)
                        + ","
                        + str(max_edge_value)
                        + ", .5, 8)"
                    },
                }
            )
            if min_node_size > 0 and max_node_size > 0:
                mapper = (
                    "mapData(radius,"
                    + str(min_node_size)
                    + ","
                    + str(max_node_size)
                    + ", 15, 50)"
                )
                stylesheet.append(
                    {
                        "selector": "node",
                        "style": {"width": mapper, "height": mapper},
                    }
                )
            args["stylesheet"] = stylesheet
            args["layout"] = layout

            cy_elements, _mouseover_node = utils_old.networkx_to_cytoscape(vis_graph)

            app_net = get_cytoscape_network(cy_elements, identifier, args)
            # args['mouseover_node'] = mouseover_node

            net = {
                "notebook": [cy_elements, stylesheet, layout],
                "app": app_net,
                "net_tables": (nodes_table, edges_table),
                "net_tables_viz": (nodes_fig_table, edges_fig_table),
                "net_json": json_graph.node_link_data(graph),
            }
    return net


def get_network_style(
    node_colors: dict[str, str], color_edges: bool
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """
    This function uses a dictionary of nodes and colors and creates a stylesheet and layout for a network.

    :param dict node_colors: dictionary with node names as keys and colors as values.
    :param bool color_edges: if True, add edge coloring to stylesheet (red for positive width, blue for negative).
    :return: stylesheet (list of dictionaries specifying the style for a group of elements, a class of elements, or a single element) and \
                layout (dictionary specifying how the nodes should be positioned on the canvas).
    """

    color_selector = (
        "{'selector': '[name = \"KEY\"]', 'style': {'background-color': \"VALUE\"}}"
    )
    stylesheet = [
        {
            "selector": "node",
            "style": {
                "label": "data(name)",
                "text-valign": "center",
                "text-halign": "center",
                "border-color": "gray",
                "border-width": "1px",
                "font-size": "12",
                "opacity": 0.75,
            },
        },
        {
            "selector": "edge",
            "style": {
                "label": "data(label)",
                "curve-style": "bezier",
                "opacity": 0.7,
                "font-size": "4",
            },
        },
    ]

    layout = {
        "name": "cose",
        "idealEdgeLength": 100,
        "nodeOverlap": 20,
        "refresh": 20,
        "randomize": False,
        "componentSpacing": 100,
        "nodeRepulsion": 400000,
        "edgeElasticity": 100,
        "nestingFactor": 5,
        "gravity": 80,
        "numIter": 1000,
        "initialTemp": 200,
        "coolingFactor": 0.95,
        "minTemp": 1.0,
    }

    if color_edges:
        stylesheet.extend(
            [
                {"selector": "[width < 0]", "style": {"line-color": "#4dc3d6"}},
                {"selector": "[width > 0]", "style": {"line-color": "#d6604d"}},
            ]
        )

    for k, v in node_colors.items():
        stylesheet.append(
            ast.literal_eval(
                color_selector.replace("KEY", k.replace("'", "")).replace("VALUE", v)
            )
        )

    return stylesheet, layout


def visualize_notebook_network(
    network: list[list[dict[str, object]] | dict[str, object]],
    notebook_type: str = "jupyter",
    layout: dict[str, object] | None = None,
) -> Cytoscape | None:
    """
    This function returns a Cytoscape network visualization for Jupyter notebooks

    :param tuple network: tuple with two dictionaries: network data and stylesheet (see get_network(data, identifier, args)).
    :param str notebook_type: the type of notebook where the network will be visualized (currently only jupyter notebook is supported)
    :param dict layout: specific layout properties (see https://dash.plot.ly/cytoscape/layout)
    :return: cyjupyter.cytoscape.Cytoscape object

    Example::

        net = get_network(clincorr.dropna(), identifier='corr', args={'source':'node1', 'target':'node2',
                                                            'cutoff':0, 'cutoff_abs':True,
                                                            'values':'weight','node_size':'degree',
                                                            'title':'Network Figure', 'color_weight': True})
        visualize_notebook_network(net['notebook'], notebook_type='jupyter', layout={'width':'100%', 'height':'700px'})
    """
    if layout is None:
        layout = {}
    net = None
    if len(layout) == 0:
        layout = {
            "name": "cose",
            "idealEdgeLength": 100,
            "nodeOverlap": 20,
            "refresh": 20,
            "randomize": False,
            "componentSpacing": 100,
            "nodeRepulsion": 400000,
            "edgeElasticity": 100,
            "nestingFactor": 5,
            "gravity": 80,
            "numIter": 1000,
            "initialTemp": 200,
            "coolingFactor": 0.95,
            "minTemp": 1.0,
        }
    if notebook_type == "jupyter":
        net = Cytoscape(
            data={"elements": network[0]}, visual_style=network[1], layout=layout
        )
    elif notebook_type == "jupyterlab":
        pass

    return net


def visualize_notebook_path(
    path: html.Div, notebook_type: str = "jupyter"
) -> cyto.Cytoscape | None:
    """
    This function returns a Cytoscape network visualization for Jupyter notebooks

    :param pathlib.Path object: dash_html_components object with the cytoscape network
                        (returned by get_cytoscape_network())
    :param str notebook_type: the type of notebook where the network will be visualized
                              (currently only jupyter notebook is supported)
    :param dict layout: specific layout properties (see https://dash.plot.ly/cytoscape/layout)
    :return: cyjupyter.cytoscape.Cytoscape object

    Example::

        net = get_cytoscape_network(G, identifier='corr', args={'title':'Cytoscape path',
                                                            'stylesheet':stylesheet,
                                                            'layout': layout})
        visualize_notebook_path(net, notebook_type='jupyter')
    """
    net = None
    if notebook_type == "jupyter":
        net = path.children[1]
    elif notebook_type == "jupyterlab":
        pass

    return net


def get_pca_plot(
    data: tuple[pd.DataFrame, pd.DataFrame, pd.Series],
    identifier: str,
    args: dict[str, object],
) -> go.Figure:
    """
    This function creates a pca plot with scores and top "args['loadings']" loadings.

    .. deprecated::
        Use :func:`vuecore.dimensionality_reduction.get_embedding_plot_interactive`
        (or ``get_embedding_plot_static``) instead.

    :param tuple data: tuple with three pandas objects: scores, loadings and variance.
    :param str identifier: unused, kept for backwards compatibility.
    :param dict args: see below
    :Arguments:
        * **loadings** (int) -- number of features with highest loading values \
                                to be displayed in the pca plot
        * **factor** (float) -- factor the loadings are multiplied with \
                                (default: scaled to the range of the scores)
        * **title** (str) -- title of the figure
        * **x_title** (str) -- plot x axis title
        * **y_title** (str) -- plot y axis title
        * **group** (str) -- column in scores with the groups
        * **hovering_cols** (list) -- columns in scores shown when hovering
        * **colors** (dict) -- dictionary with colors to be used for each group
        * **height** (int) -- plot height
        * **width** (int) -- plot width
    :return: PCA figure.
    """
    warnings.warn(
        "get_pca_plot is deprecated, use "
        "vuecore.dimensionality_reduction.get_embedding_plot_interactive instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    pca_data, loadings, _variance = data
    return get_embedding_plot_interactive(
        pca_data,
        loadings=loadings,
        group=args.get("group", None),
        top_n_loadings=args.get("loadings", 15),
        loading_factor=args.get("factor"),
        title=args.get("title", "PCA"),
        x_title=args.get("x_title", "PC1"),
        y_title=args.get("y_title", "PC2"),
        height=args.get("height", 800),
        width=args.get("width", 800),
        colors=args.get("colors"),
        hovering_cols=args.get("hovering_cols"),
    )


def get_sankey_plot(
    data: pd.DataFrame,
    identifier: str,
    args: dict[str, object] | None = None,
) -> dcc.Graph:
    """
    This function generates a Sankey plot in Plotly.

    :param data: Pandas DataFrame with the format: source  target  weight.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below
    :Arguments:
        * **source** (str) -- name of the column containing the source
        * **target** (str) -- name of the column containing the target
        * **weight** (str) -- name of the column containing the weight
        * **source_colors** (str) -- name of the column in data that contains\
            the colors of each source item
        * **target_colors** (str) -- name of the column in data that contains\
            the colors of each target item
        * **title** (str) -- plot title
        * **orientation** (str) -- whether to plot horizontal ('h') or vertical ('v')
        * **valueformat** (str) -- how to show the value ('.0f')
        * **width** (int) -- plot width
        * **height** (int) -- plot height
        * **font** (int) -- font size
    :return: dcc.Graph

    Example::

        result = get_sankey_plot(data,
                                 identifier='sankeyplot',
                                 args={'source':'source',
                                       'target':'target',
                                       'weight':'weight',
                                       'source_colors':'source_colors',
                                       'target_colors':'target_colors','
                                       'orientation': 'h',
                                       'valueformat': '.0f',
                                       'width':800, 'height':800,
                                       'font':12,
                                       'title':'Sankey plot'}
                                )
    """
    if args is None:
        args = {
            "source": "source",
            "target": "target",
            "weight": "weight",
            "source_colors": "source_colors",
            "target_colors": "target_colors",
            "orientation": "h",
            "valueformat": ".0f",
            "width": 800,
            "height": 800,
            "font": 12,
            "title": "Sankey plot",
        }
    figure = {}
    if data is not None and not data.empty:
        nodes = list(set(data[args["source"]].tolist() + data[args["target"]].tolist()))
        if "source_colors" in args:
            node_colors = dict(zip(data[args["source"]], data[args["source_colors"]]))
        else:
            scolors = ["#045a8d"] * len(data[args["source"]].tolist())
            node_colors = dict(zip(data[args["source"]], scolors))
            args["source_colors"] = "source_colors"
            data["source_colors"] = scolors

        hover_data = []
        if "hover" in args:
            hover_data = [str(t).upper() for t in data[args["hover"]].tolist()]

        if "target_colors" in args:
            node_colors.update(
                dict(zip(data[args["target"]], data[args["target_colors"]]))
            )
        else:
            scolors = ["#a6bddb"] * len(data[args["target"]].tolist())
            node_colors.update(dict(zip(data[args["target"]], scolors)))
            args["target_colors"] = "target_colors"
            data["target_colors"] = scolors

        data_trace = {
            "type": "sankey",
            "orientation": args.get("orientation", "h"),
            "valueformat": args.get("valueformat", ".0f"),
            "arrangement": "snap",
            "node": {
                "pad": args.get("pad", 10),
                "thickness": args.get("thickness", 10),
                "line": {"color": "black", "width": 0.3},
                "label": nodes,
                "color": [
                    (
                        "rgba" + str(hex2rgb(node_colors[c]))
                        if node_colors[c].startswith("#")
                        else node_colors[c]
                    )
                    for c in nodes
                ],
            },
            "link": {
                "source": [list(nodes).index(i) for i in data[args["source"]].tolist()],
                "target": [list(nodes).index(i) for i in data[args["target"]].tolist()],
                "value": data[args["weight"]].tolist(),
                "color": [
                    "rgba" + str(hex2rgb(c)) if c.startswith("#") else c
                    for c in data[args["source_colors"]].tolist()
                ],
                "label": hover_data,
            },
        }
        layout = {
            "width": args.get("width", 800),
            "height": args.get("height", 800),
            "title": args["title"],
            "annotations": [
                {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
            ],
            "font": {
                "size": args.get("font", 12),
            },
            "template": "plotly_white",
        }

        figure = {"data": [data_trace], "layout": layout}

    return dcc.Graph(id=identifier, figure=figure)


def get_table(
    data: pd.DataFrame | None, identifier: str, args: dict[str, object]
) -> html.Div:
    """
    This function converts a pandas dataframe into an interactive table for viewing,
    editing and exploring large datasets.

    For more information visit https://dash.plot.ly/datatable.

    :param data: pandas dataframe.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param str title: table title.
    :param subset: selects columns from dataframe to be used. If None, the entire dataframe is used.
    :type subest: str, list or None
    :return: new Dash div containing title and interactive table.

    Example::

        result = get_table(data, identifier='table', title='Table Figure', subset = None)
    """
    table = []
    if data is not None and isinstance(data, pd.DataFrame) and not data.empty:
        cols = []
        title = "Table"
        if "title" in args:
            title = args["title"]
        if "index" in args:
            if isinstance(args["index"], list):
                cols = args["index"]
            else:
                cols.append(args["index"])
        if "cols" in args and args["cols"] is not None and len(args["cols"]) > 0:
            selected_cols = list(set(args["cols"]).intersection(data.columns))
            if len(selected_cols) > 0:
                data = data[selected_cols + cols]
            else:
                data = pd.DataFrame()
                table.append(
                    html.Div(
                        children=[
                            dcc.Markdown(
                                "### Columns not found: {}".format(
                                    ",".join(args["cols"])
                                )
                            )
                        ]
                    )
                )
        if "rows" in args and args["rows"] is not None and len(args["rows"]) > 0:
            selected_rows = list(set(args["rows"]).intersection(data.index))
            if len(selected_rows) > 0:
                data = data.loc[selected_rows]
            else:
                data = pd.DataFrame()
                table.append(
                    html.Div(
                        children=[
                            dcc.Markdown(
                                "### Rows not found: {}".format(",".join(args["rows"]))
                            )
                        ]
                    )
                )
        if "head" in args and len(args["head"]) > 1:
            data = data.iloc[: args["head"][0], : args["head"][1]]
        list_cols = data.applymap(lambda x: isinstance(x, list)).all()
        list_cols = list_cols.index[list_cols].tolist()

        for c in list_cols:
            data[c] = data[c].apply(lambda x: ";".join([str(i) for i in x]))

        data_trace = dash_table.DataTable(
            id="table_" + identifier,
            data=data.astype(str).to_dict("rows"),
            columns=[
                {"name": str(i).replace("_", " ").title(), "id": i}
                for i in data.columns
            ],
            # css=[{
            #     'selector': '.dash-cell div.dash-cell-value',
            #     'rule': 'display: inline; white-space: inherit;'
            #             ' overflow: inherit; text-overflow: inherit;'
            # }],
            style_data={"whiteSpace": "normal", "height": "auto"},
            style_cell={
                "height": "fit-content",
                "whiteSpace": "normal",
                "minWidth": "130px",
                "maxWidth": "200px",
                "textAlign": "left",
                "padding": "1px",
                "vertical-align": "top",
                "overflow": "hidden",
                "textOverflow": "ellipsis",
            },
            style_cell_conditional=[
                {"if": {"column_id": i}, "width": str(20 + round(len(i) * 20)) + "px"}
                for i in data.columns
            ],
            style_table={
                "height": "fit-content",
                #    "max-height": "500px",
                # "width": "fit-content",
                #    "max-width": "1500px",
                #    'overflowY': 'scroll',
                "overflowX": "scroll",
            },
            style_header={
                "backgroundColor": "#2b8cbe",
                "fontWeight": "bold",
                "position": "sticky",
            },
            style_data_conditional=[
                {
                    "if": {
                        "column_id": "rejected",
                        "filter_query": '{rejected} eq "True"',
                    },
                    "backgroundColor": "#3B8861",
                    "color": "white",
                },
            ],
            fixed_rows={"headers": True, "data": 0},
            filter_action="native",
            row_selectable="multi",
            page_current=0,
            page_size=25,
            page_action="native",
            sort_action="custom",
        )
        table.extend([html.H2(title), data_trace])

    return html.Div(id=identifier, children=table)


def get_multi_table(
    data: dict[str, pd.DataFrame] | None, identifier: str, title: str
) -> html.Div:
    tables = [html.H2(title)]
    if data is not None and isinstance(data, dict):
        for subtitle in data:
            df = data[subtitle]
            if len(df.columns) > 10:
                df = df.transpose()
            table = get_table(
                df, identifier=identifier + "_" + subtitle, args={"title": subtitle}
            )
            if table is not None:
                tables.append(table)

    return html.Div(tables)


def get_violinplot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> list[dcc.Graph]:
    """
    This function creates a violin plot for all columns in the input dataframe.

    :param data: pandas dataframe with samples as rows and dependent variables as columns.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below
    :Arguments:
        * **drop_cols** (list) -- column labels to be dropped from the dataframe.
        * **group** (str) -- name of the column containing the group.
    :return: list of violion plots within the <div id="_dash-app-content">.

    Example::

        result = get_violinplot(data,
                                identifier='violinplot,
                                args={'drop_cols':['sample', 'subject'],
                                      'group':'group'}
                                )
    """
    df = data.copy()
    graphs = []
    color_map = {}
    if "colors" in args:
        color_map = args["colors"]
    if "drop_cols" in args and len(
        list(set(args["drop_cols"]).intersection(df.columns))
    ) == len(args["drop_cols"]):
        df = df.drop(args["drop_cols"], axis=1)

    for c in df.columns.unique():
        if c != args["group"]:
            figure = create_violinplot(
                df, x=args["group"], y=c, color=args["group"], color_map=color_map
            )
            figure.update_layout(
                annotations=[
                    {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
                ],
                template="plotly_white",
            )
            graphs.append(dcc.Graph(id=identifier + "_" + c, figure=figure))

    return graphs


def create_violinplot(
    df: pd.DataFrame,
    x: str,
    y: str,
    color: str,
    color_map: dict[str, str] | None = None,
) -> go.Figure:
    """
    This function creates traces for a simple violin plot.

    :param df: pandas dataframe with samples as rows and dependent variables as columns.
    :param (str) x: name of the column containing the group.
    :param (str) y: name of the column with the dependent variable.
    :param (str) color: name of the column used for coloring.
    :param (dict) color_map: dictionary with custom colors
    :return: plotly figure.

    Example::

        result = create_violinplot(df, x='group', y='protein a', color='group', color_map={})
    """
    # traces = [] # ! or is this some hack?
    if color_map is None:
        color_map = {}
    violin = px.violin(
        df, x=x, y=y, color=color, color_discrete_map=color_map, box=True, points="all"
    )

    return violin


def get_clustergrammer_plot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> html.Div | None:
    """
    This function takes a pandas dataframe, calculates clustering,
    and generates the visualization json.

    For more information visit https://github.com/MaayanLab/clustergrammer-py.

    :param data: long-format pandas dataframe with columns 'node1' (source), 'node2' (target)
                 and 'weight'
    :param str identifier: id used to identify the div where the figure will be generated
    :param dict args: see below
    :Arguments:
        * **format** (str) -- defines if dataframe needs to be converted from 'edgelist' to matrix
        * **title** (str) -- plot title
    :return: Dash Div with heatmap plot from Clustergrammer web-based tool
    """
    from clustergrammer2 import net as clustergrammer_net

    div = None
    if not data.empty:
        if "format" in args and args["format"] == "edgelist":
            data = data[["node1", "node2", "weight"]].pivot(
                index="node1", columns="node2"
            )
        clustergrammer_net.load_df(data)

        link = get_clustergrammer_link(clustergrammer_net, filename=None)

        iframe = html.Iframe(src=link, width=1000, height=900)

        div = html.Div([html.H2(args["title"]), iframe])
    return div


def get_parallel_plot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function creates a parallel coordinates plot, with sample groups as the different
    dimensions.

    :param data: pandas dataframe with groups as rows and dependent variables as columns.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **group** (str) -- name of the column containing the groups.
        * **zscore** (bool) -- if True, calculates the z score of each values in the row, \
            relative to the row mean and standard deviation.
        * **color** (str) -- line color.
        * **title** (str) -- plot title.
    :return: parallel plot figure within <div id="_dash-app-content"> .

    Example::

        result = get_parallel_plot(data,
                                   identifier='parallel plot',
                                   args={'group':'group',
                                         'zscore':True,
                                         'color':'blue',
                                         'title':'Parallel Plot'}
                                    )
    """
    fig = None
    if "group" in args:
        group = args["group"]
        if args.get("zscore"):
            data = data.set_index(group).apply(zscore)
            data = data.reset_index()
        color = "#de77ae"
        if "color" in args:
            color = args["color"]
        group_values = data.groupby(group).mean()
        min_val = group_values._get_numeric_data().min().min()
        max_val = group_values._get_numeric_data().max().max()
        dims = []
        for i in group_values.index:
            values = group_values.loc[i].values.tolist()

            dim = {"label": i, "range": [min_val, max_val], "values": values}
            dims.append(dim)

        fig_data = [go.Parcoords(line={"color": color}, dimensions=dims)]
        layout = go.Layout(
            title=args["title"],
            annotations=[
                {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
            ],
            template="plotly_white",
        )

        fig = {"data": fig_data, "layout": layout}

    return dcc.Graph(id=identifier, figure=fig)


def get_parallel_coord_plot(
    data: pd.DataFrame, identifier: str, args: dict[str, object]
) -> go.Figure:
    color = args["color"]
    labels = {c: c for c in data.columns if c != color}
    fig = px.parallel_coordinates(data, color=color, labels=labels)
    return fig


def get_WGCNAPlots(
    data: dict[str, object], identifier: str
) -> list[html.H2 | html.Div | dcc.Graph]:
    """
    Takes data from runWGCNA function and builds WGCNA plots.

    :param data: tuple with multiple pandas dataframes.
    :param str identifier: is the id used to identify the div where the figure will be generated.
    :return: list of dcc.Graph.
    """
    graphs = [html.H2("Weighted Gene Co-expression Network Analysis")]
    data = tuple(data[k] for k in data)

    if data is not None:
        (
            dissTOM,
            moduleColors,
            Features_per_Module,
            _MEs,
            moduleTraitCor,
            textMatrix,
            METDiss,
            METcor,
        ) = data
        plots = []
        plots.append(
            wgcna.plot_complex_dendrogram(
                dissTOM,
                moduleColors,
                title="Co-expression: dendrogram and module colors",
                dendro_labels=dissTOM.columns,
                distfun=None,
                linkagefun="ward",
                hang=0.1,
                subplot="module colors",
                col_annotation=True,
                width=1000,
                height=800,
            )
        )
        plots.append(
            get_table(
                Features_per_Module,
                identifier="",
                args={
                    "title": "Proteins/Genes module color",
                    "colors": ("#C2D4FF", "#F5F8FF"),
                    "cols": None,
                    "rows": None,
                },
            )
        )
        plots.append(
            wgcna.plot_labeled_heatmap(
                moduleTraitCor,
                textMatrix,
                title="Module-Clinical variable relationships",
                colorscale=[[0, "#67a9cf"], [0.5, "#f7f7f7"], [1, "#ef8a62"]],
                row_annotation=True,
                width=1000,
                height=800,
            )
        )
        dendro_tree = wgcna_analysis.get_dendrogram(
            METDiss, METDiss.index, distfun=None, linkagefun="ward", div_clusters=False
        )
        if dendro_tree is not None:
            dendrogram_ = dendrogram.plot_dendrogram(
                dendro_tree, hang=0.9, cutoff_line=False
            )

            layout = go.Layout(
                width=900,
                height=900,
                showlegend=False,
                title="",
                xaxis={
                    "domain": [0, 1],
                    "range": [
                        np.min(dendrogram_["layout"]["xaxis"]["tickvals"]) - 6,
                        np.max(dendrogram_["layout"]["xaxis"]["tickvals"]) + 4,
                    ],
                    "showgrid": False,
                    "zeroline": True,
                    "ticks": "",
                    "automargin": True,
                    "anchor": "y",
                },
                yaxis={
                    "domain": [0.7, 1],
                    "autorange": True,
                    "showgrid": False,
                    "zeroline": False,
                    "ticks": "outside",
                    "title": "Height",
                    "automargin": True,
                    "anchor": "x",
                },
                xaxis2={
                    "domain": [0, 1],
                    "autorange": True,
                    "showgrid": True,
                    "zeroline": False,
                    "ticks": "",
                    "showticklabels": False,
                    "automargin": True,
                    "anchor": "y2",
                },
                yaxis2={
                    "domain": [0, 0.64],
                    "autorange": True,
                    "showgrid": False,
                    "zeroline": False,
                    "automargin": True,
                    "anchor": "x2",
                },
            )

            if not (
                all(
                    list(
                        METcor.columns.map(
                            lambda x: METcor[x].between(-1, 1, inclusive=True).all()
                        )
                    )
                )
            ):
                df = wgcna_analysis.get_percentiles_heatmap(
                    METcor, dendro_tree, bydendro=True, bycols=False
                ).T
            else:
                df = wgcna_analysis.df_sort_by_dendrogram(
                    wgcna_analysis.df_sort_by_dendrogram(METcor, dendro_tree).T,
                    dendro_tree,
                )

            heatmap = wgcna.get_heatmap(
                df,
                colorscale=[[0, "#67a9cf"], [0.5, "#f7f7f7"], [1, "#ef8a62"]],
                color_missing=False,
            )

            figure = tools.make_subplots(rows=2, cols=1, print_grid=False)

            for i in list(dendrogram_["data"]):
                figure.append_trace(i, 1, 1)
            for j in list(heatmap["data"]):
                figure.append_trace(j, 2, 1)

            figure["layout"] = layout
            figure["layout"]["template"] = "plotly_white"
            figure["layout"].update(
                {
                    "xaxis": {
                        "domain": [0, 1],
                        "ticks": "",
                        "showticklabels": False,
                        "anchor": "y",
                    },
                    "xaxis2": {
                        "domain": [0, 1],
                        "ticks": "",
                        "showticklabels": True,
                        "anchor": "y2",
                    },
                    "yaxis": {"domain": [0.635, 1], "anchor": "x"},
                    "yaxis2": {
                        "domain": [0.0, 0.635],
                        "ticks": "",
                        "showticklabels": True,
                        "anchor": "x2",
                    },
                }
            )

            plots.append(figure)

            graphs = []
            for i, j in enumerate(plots):
                if isinstance(j, html.Div):
                    graphs.append(j)
                else:
                    graphs.append(dcc.Graph(id=identifier + "_" + str(i), figure=j))

    return graphs


def getMapperFigure(data: dict[str, object], identifier: str, title: str) -> dcc.Graph:
    """
    This function uses the KeplerMapper python package to visualize high-dimensional data and generate a FigureWidget that can be shown or editted.
    This method is suitable for use in Jupyter notebooks. For more information visit https://kepler-mapper.scikit-tda.org/reference/stubs/kmapper.plotlyviz.plotlyviz.html.

    :param data: dictionary. Simplicial complex output from the KeplerMapper map method.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param str title: plot title.
    :return: plotly FigureWidget within <div id="_dash-app-content"> .
    """
    from kmapper import plotlyviz

    pl_brewer = [
        [0.0, "#67001f"],
        [0.1, "#b2182b"],
        [0.2, "#d6604d"],
        [0.3, "#f4a582"],
        [0.4, "#fddbc7"],
        [0.5, "#000000"],
        [0.6, "#d1e5f0"],
        [0.7, "#92c5de"],
        [0.8, "#4393c3"],
        [0.9, "#2166ac"],
        [1.0, "#053061"],
    ]
    figure = plotlyviz.plotlyviz(
        data,
        title=title,
        colorscale=pl_brewer,
        color_function_name="Group",
        factor_size=7,
        edge_linewidth=2.5,
        node_linecolor="rgb(200,200,200)",
        width=1200,
        height=1200,
        bgcolor="rgba(240, 240, 240, 0.95)",
        left=50,
        bottom=50,
        summary_height=300,
        summary_width=400,
        summary_left=20,
        summary_right=20,
        hist_left=25,
        hist_right=25,
        member_textbox_width=800,
    )
    return dcc.Graph(id=identifier, figure=figure)


def get_2_venn_diagram(
    data: pd.DataFrame, identifier: str, cond1: str, cond2: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function extracts the exlusive features in cond1 and cond2 and their common features,
    and build a two-circle venn diagram.

    :param data: pandas dataframe with features as rows and group identifiers as columns.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param str cond1: identifier of first group.
    :param str cond2: identifier of second group.
    :param dict args: see below.
    :Arguments:
        * **colors** (dict) -- dictionary with cond1 and cond2 as keys, and color codes as values.
        * **title** (str) -- plot title.
    :return: two-circle venn diagram figure within <div id="_dash-app-content">.

    Example::

        result = get_2_venn_diagram(data,
                                    identifier='venn2',
                                    cond1='group1',
                                    cond2='group2',
                                    args={'color':{'group1':'blue', 'group2':'red'},
                                          'title':'Two-circle Venn diagram'}
                                )

    """
    figure = {}
    figure["data"] = []
    unique1 = len(
        set(data[cond1].dropna().index).difference(data[cond2].dropna().index)
    )  # /total
    unique2 = len(
        set(data[cond2].dropna().index).difference(data[cond1].dropna().index)
    )  # /total
    intersection = len(
        set(data[cond1].dropna().index).intersection(data[cond2].dropna().index)
    )  # /total

    return plot_2_venn_diagram(
        cond1, cond2, unique1, unique2, intersection, identifier, args
    )


def plot_2_venn_diagram(
    cond1: str,
    cond2: str,
    unique1: int,
    unique2: int,
    intersection: int,
    identifier: str,
    args: dict[str, object],
) -> dcc.Graph:
    """
    This function creates a simple non area-weighted two-circle venn diagram.

    :param str cond1: label of the first circle.
    :param str cond2: label of the second circle.
    :param int unique1: number of features exclusive to cond1.
    :param int unique2: number of features exclusive to cond2.
    :parm int intersection: number of features common to cond1 and cond2.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **colors** (dict) -- dictionary with cond1 and cond2 as keys, and color codes as values.
        * **title** (str) -- plot title.
    :return: two-circle venn diagram figure within <div id="_dash-app-content">.

    Example::

        result = plot_2_venn_diagram(cond1='group1',
                                     cond2='group2',
                                     unique1=10,
                                     unique2=15,
                                     intersection=8,
                                     identifier='vennplot',
                                     args={'color':{'group1':'blue', 'group2':'red'},
                                           'title':'Two-circle Venn diagram'}
                                    )

    """
    figure = {}
    figure["data"] = []

    figure["data"] = [
        go.Scattergl(
            x=[1, 1.75, 2.5],
            y=[1, 1, 1],
            text=[str(unique1), str(intersection), str(unique2)],
            mode="text",
            textfont={
                "color": "black",
                "size": 14,
                "family": "Arial",
            },
        )
    ]

    if "colors" not in args:
        args["colors"] = {cond1: "#a6bddb", cond2: "#045a8d"}

    figure["layout"] = {
        "xaxis": {
            "showticklabels": False,
            "showgrid": False,
            "zeroline": False,
        },
        "yaxis": {
            "showticklabels": False,
            "showgrid": False,
            "zeroline": False,
        },
        "shapes": [
            {
                "opacity": 0.3,
                "xref": "x",
                "yref": "y",
                "fillcolor": args["colors"][cond1],
                "x0": 0,
                "y0": 0,
                "x1": 2,
                "y1": 2,
                "type": "circle",
                "line": {
                    "color": args["colors"][cond1],
                },
            },
            {
                "opacity": 0.3,
                "xref": "x",
                "yref": "y",
                "fillcolor": args["colors"][cond2],
                "x0": 1.5,
                "y0": 0,
                "x1": 3.5,
                "y1": 2,
                "type": "circle",
                "line": {
                    "color": args["colors"][cond2],
                },
            },
        ],
        "margin": {"l": 20, "r": 20, "b": 100},
        "height": 600,
        "width": 800,
        "title": args["title"],
        "template": "plotly_white",
    }

    return dcc.Graph(id=identifier, figure=figure)


def get_wordcloud(
    data: pd.DataFrame | str,
    identifier: str,
    args: dict[str, object] | None = None,
) -> dcc.Graph | None:
    """
    This function generates a Wordcloud based on the natural text in a pandas dataframe column.

    :param data: pandas dataframe with columns: 'PMID', 'abstract', 'authors', 'date', 'journal',
                 'keywords', 'title', 'url', 'Proteins', 'Diseases'.
    :param str identifier: id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **text_col** (str) -- name of column containing the natural text used to \
                                generate the wordcloud.
        * **stopwords** (list) -- list of words that will be eliminated.
        * **max_words** (int) -- maximum number of words.
        * **max_font_size** (int) -- maximum font size for the largest word.
        * **margin** (int) -- plot margin size.
        * **width** (int) -- width of the plot.
        * **height** (int) -- height of the plot.
        * **title** (str) -- plot title.
    :return: wordcloud figure within <div id="_dash-app-content">.

    Example::

        result = get_wordcloud(data,
                               identifier='wordcloud',
                               args={'stopwords':['BACKGROUND',
                                                  'CONCLUSION',
                                                  'RESULT',
                                                  'METHOD',
                                                  'CONCLUSIONS',
                                                  'RESULTS',
                                                  'METHODS'],
                                    'max_words': 400,
                                    'max_font_size': 100,
                                    'width':700,
                                    'height':700,
                                    'margin': 1}
                                )
    """
    if args is None:
        args = {
            "stopwords": [],
            "max_words": 400,
            "max_font_size": 100,
            "width": 700,
            "height": 700,
            "margin": 1,
        }
    figure = None
    if data is not None:
        nltk.download("stopwords")
        sw = set(stopwords.words("english")).union(set(STOPWORDS))
        sw.update(
            [
                "patient",
                "protein",
                "gene",
                "proteins",
                "genes",
                "using",
                "review",
                "identified",
                "identify",
                "expression",
                "role",
                "functions",
                "factors",
                "cell",
                "function",
                "human",
                "may",
                "found",
                "well",
                "analysis",
                "recent",
                "data",
                "include",
                "including",
                "specific",
                "involve",
                "study",
                "information",
                "studies",
                "demonstrate",
                "demonstrated",
                "associated",
                "show",
                "Changes",
                "showed",
                "high",
                "low",
                "level",
                "system",
                "change",
                "different",
                "pathways",
                "similar",
                "several",
                "many",
                "factor",
                "peptide",
                "based",
                "lead",
                "processes",
                "finding",
                "pathway",
                "process",
                "disease",
                "performed",
                "p",
                "p-value",
                "model",
                "value",
                "line",
                "mechanism",
                "patients",
                "mechanisms",
                "known",
                "increased",
                "cells",
                "decreased",
                "involved",
                "complex",
                "levels",
                "type",
                "activity",
                "new",
                "contribute",
                "approach",
                "significant",
                "significantly",
                "propose",
                "suggests",
                "biological",
                "suggest",
                "lines",
                "clinical",
                "provide",
                "tissue",
                "number",
                "via",
                "important",
                "co",
                "profile",
                "vitro",
                "complexes",
                "domain",
                "signaling",
                "induced",
                "regulation",
                "signature",
                "dependent",
                "diseases",
                "vivo",
                "promote",
                "Thus",
                "used",
                "related",
                "key",
                "shown",
                "first",
                "one",
                "two",
                "research",
                "pattern",
                "major",
                "novel",
                "effect",
                "affect",
                "multiple",
                "present",
                "normal",
                "Finally",
                "signalling",
                "Although",
                "play",
                "discuss",
                "risk",
                "association",
                "underlying",
            ]
        )
        if "stopwords" in args:
            sw = sw.union(args["stopwords"])

        if isinstance(data, pd.DataFrame):
            if not data.empty:
                if "text_col" in args:
                    text = "".join(
                        str(a) for a in data[args["text_col"]].unique().tolist()
                    )
                else:
                    return None
            else:
                return None
        else:
            text = data

        wc = WordCloud(
            stopwords=sw,
            max_words=args["max_words"],
            max_font_size=args["max_font_size"],
            background_color="white",
            margin=args["margin"],
        )
        wc.generate(text)

        word_list = []
        freq_list = []
        fontsize_list = []
        position_list = []
        orientation_list = []
        color_list = []

        for (word, freq), fontsize, position, orientation, color in wc.layout_:
            word_list.append(word)
            freq_list.append(freq)
            fontsize_list.append(fontsize)
            position_list.append(position)
            orientation_list.append(orientation)
            color_list.append(color)

        # get the positions
        x = []
        y = []
        for j, i in enumerate(position_list):
            x.append(i[1] + fontsize_list[j] + 10)
            y.append(i[0] + 5)

        # get the relative occurence frequencies
        new_freq_list = []
        for i in freq_list:
            new_freq_list.append(i * 70)

        trace = go.Scattergl(
            x=x,
            y=y,
            textfont={"size": new_freq_list, "color": color_list},
            hoverinfo="text",
            hovertext=[f"{w} freq: {f}" for w, f in zip(word_list, freq_list)],
            mode="text",
            text=word_list,
        )

        layout = go.Layout(
            xaxis={
                "showgrid": False,
                "showticklabels": False,
                "zeroline": False,
                "automargin": True,
            },
            yaxis={
                "showgrid": False,
                "showticklabels": False,
                "zeroline": False,
                "automargin": True,
            },
            width=args["width"],
            height=args["height"],
            title=args["title"],
            annotations=[
                {"xref": "paper", "yref": "paper", "showarrow": False, "text": ""}
            ],
            template="plotly_white",
        )

        figure = {"data": [trace], "layout": layout}

    return dcc.Graph(id=identifier, figure=figure)


def get_cytoscape_network(
    net: list[dict[str, object]], identifier: str, args: dict[str, object]
) -> html.Div:
    """
    This function creates a Cytoscpae network in dash.

    For more information visit https://dash.plot.ly/cytoscape.

    :param dict net: dictionary in which each element (key) is defined by a dictionary with 'id'
                and 'label' (if it is a node) or 'source', 'target' and 'label' (if it is an edge).
    :param str identifier: is the id used to identify the div where the figure will be generated.
    :param dict args: see below.
    :Arguments:
        * **title** (str) -- title of the figure.
        * **stylesheet** (list[dict]) -- specifies the style for a group of elements, \
            a class of elements, or a single element (accepts two keys 'selector' and 'style').
        * **layout** (dict) -- specifies how the nodes should be positioned on the screen.
    :return: network figure within <div id="_dash-app-content">.
    """
    height = "700px"
    width = "100%"
    if "height" in args:
        height = args["height"]
    if "width" in args:
        width = args["width"]
    cytonet = cyto.Cytoscape(
        id=identifier,
        stylesheet=args["stylesheet"],
        elements=net,
        layout=args["layout"],
        minZoom=0.2,
        maxZoom=1.5,
        # mouseoverNodeData=args['mouseover_node'],
        style={"width": width, "height": height},
    )
    net_div = html.Div([html.H2(args["title"]), cytonet])

    return net_div


def save_DASH_plot(
    plot: go.Figure | dcc.Graph,
    name: str,
    plot_format: str = "svg",
    directory: str = ".",
    width: int = 800,
    height: int = 700,
) -> None:
    """
    This function saves a plotly figure to a specified directory, in a determined format.

    :param plot: plotly figure (dictionary with data and layout)
    :param str name: name of the figure
    :param str plot_format: suffix of the saved file ('svg', 'pdf', 'png', 'jpeg', 'jpg')
    :param str directory: folder where figure is to be saved
    :return: figure saved in directory
    :raises ValueError: if ``plot_format`` is not supported
    :raises RuntimeError: if writing the file fails (message names the file)

    Example::

        result = save_DASH_plot(plot, name='Plot example',
                                plot_format='svg', directory='/data/plots')
    """
    image_formats = ["svg", "pdf", "png", "jpeg", "jpg"]
    supported_formats = image_formats + ["json"]
    if plot_format not in supported_formats:
        raise ValueError(
            f"Unsupported plot_format '{plot_format}' for plot '{name}'. "
            f"Supported formats: {', '.join(supported_formats)}."
        )

    plot_file = os.path.join(directory, str(name) + "." + str(plot_format))
    try:
        if not os.path.exists(directory):
            os.mkdir(directory)
        if plot_format in image_formats:
            if hasattr(plot, "figure"):
                pio.write_image(plot.figure, plot_file, width=width, height=height)
            else:
                pio.write_image(plot, plot_file, width=width, height=height)
        else:
            figure_json = json.dumps(plot.figure, cls=plotly.utils.PlotlyJSONEncoder)
            with open(plot_file, "w") as f:
                f.write(figure_json)
    except (ValueError, OSError, RuntimeError, AttributeError) as err:
        # RuntimeError covers Kaleido/Chrome failures; AttributeError a json
        # export of a plot that has no `.figure`.
        raise RuntimeError(
            f"Plot '{name}' could not be saved as '{plot_file}' "
            f"(format '{plot_format}'): {err}"
        ) from err


def mpl_to_plotly(fig: Figure, ci: bool = True, legend: bool = True) -> go.Figure:
    # ToDo Test how it works for multiple groups
    # ToDo Allow visualization of CI
    # Convert mpl fig obj to plotly fig obj, resize to plotly's default
    py_fig = tls.mpl_to_plotly(fig, resize=True)
    # Add fill property to lower limit line
    if ci:
        style1 = {"fill": "tonexty"}
        # apply style
        py_fig["data"][2].update(style1)

    # change the default line type to 'step'
    # py_fig.update_traces(dict(line=go.layout.shape.Line({'dash':'solid'})))
    py_fig["data"] = py_fig["data"][0:2]
    # Delete misplaced legend annotations
    py_fig["layout"].pop("annotations", None)

    if legend:
        # Add legend, place it at the top right corner of the plot
        py_fig["layout"].update(
            font={"size": 14},
            showlegend=True,
            height=400,
            width=1000,
            template="plotly_white",
            legend=go.layout.Legend(x=1.05, y=1),
        )
    # Send updated figure object to Plotly, show result in notebook
    return py_fig


def get_km_plot_old(
    data: tuple[object, str, Axes], identifier: str, args: dict[str, object]
) -> dcc.Graph:
    figure = {}
    if len(data) == 3:
        kmfit, summary, plot = data
        if kmfit is not None:
            title = "Kaplan-meier plot" + summary
            if "title" in args:
                title = args["title"] + "--" + summary
            plot.set_title(title)
            # p = kmfit.plot(ci_force_lines=True, title=title, show_censors=True)
            figure = mpl_to_plotly(plot.figure, legend=True)

    return dcc.Graph(id=identifier, figure=figure)


def get_km_plot(
    data: tuple[list[object], str], identifier: str, args: dict[str, object]
) -> html.Div | Figure:
    figure = {}
    plot = plt.subplot(111)
    environment = "app"
    colors = None
    if "environment" in args:
        environment = args["environment"]
    if "colors" in args:
        colors = args["colors"]
    if len(data) == 2:
        kmfit, summary = data
        if kmfit is not None:
            for i, kmf in enumerate(kmfit):
                c = None
                if colors is not None:
                    c = colors[i]
                plot = kmf.plot_survival_function(show_censors=True, ax=plot, c=c)
            title = "Kaplan-meier plot " + summary
            xlabel = "Time"
            ylabel = "Survival"
            if "title" in args:
                title = args["title"] + "--" + summary
            if "xlabel" in args:
                xlabel = args["xlabel"]
            if "ylabel" in args:
                ylabel = args["ylabel"]
            plot.set_title(title)
            plot.set_xlabel(xlabel)
            plot.set_ylabel(ylabel)
            if environment == "app":
                figure = mpl_to_html_image(plot.figure, width=800)
                result = html.Div(id=identifier, children=[figure])
            else:
                result = plot.figure

    return result


def get_cumulative_hazard_plot(
    data: tuple[object, object], identifier: str, args: dict[str, object]
) -> html.Div | Figure:
    figure = {}
    plot = plt.subplot(111)
    environment = "app"
    colors = None
    if "environment" in args:
        environment = args["environment"]
    if "colors" in args:
        colors = args["colors"]
    if len(data) == 2:
        hrfit = data
        if hrfit is not None:
            for i, hrdf in enumerate(hrfit):
                c = None
                if colors is not None:
                    c = colors[i]
                plot = hrdf.plot_cumulative_hazard(ax=plot, c=c)
            title = "Cumulative Hazard plot "
            xlabel = "Time"
            ylabel = "Nelson Aalen - Cumulative Hazard"
            if "title" in args:
                title = args["title"] + "--"
            if "xlabel" in args:
                xlabel = args["xlabel"]
            if "ylabel" in args:
                ylabel = args["ylabel"]
            plot.set_title(title)
            plot.set_xlabel(xlabel)
            plot.set_ylabel(ylabel)
            if environment == "app":
                figure = mpl_to_html_image(plot.figure, width=800)
                result = html.Div(id=identifier, children=[figure])
            else:
                result = plot.figure

    return result


def get_polar_plot(
    df: pd.DataFrame, identifier: str, args: dict[str, object]
) -> dcc.Graph:
    """
    This function creates a Polar plot with data aggregated for a given group.

    :param pandas.DataFrame df: dataframe with the data to plot
    :param str identifier: identifier to be used in the app
    :param dict args: dictionary containing the arguments needed to plot the figure (
                      value_col (value to aggregate), group_col (group by), color_col (color by))
    :return: Dash Graph

    Example::

        figure = get_polar_plot(df,
                                identifier='polar',
                                args={'value_col':'intensity',
                                      'group_col':'modifier',
                                      'color_col':'group'}
                                )
    """
    figure = {}
    ptype = "bar"
    width = 800
    height = 700
    value = "value"
    group = None
    colors = None
    if not df.empty:
        if "value_col" in args:
            value = args["value_col"]
        if "theta_col" in args:
            group = args["theta_col"]
        if "color_col" in args:
            colors = args["color_col"]
        if "width" in args:
            width = args["width"]
        if "height" in args:
            height = args["height"]
        if "type" in args:
            ptype = args["type"]

        figure = go.Figure()
        if (
            value is not None
            and group is not None
            and colors is not None
            and not df.empty
        ):
            min_value = df[value].min()
            max_value = df[value].max()
            if ptype == "line":
                for color in df[colors].unique():
                    cdf = df[df[colors] == color]
                    figure.add_trace(
                        go.Scatterpolar(
                            r=cdf[value],
                            theta=cdf[group],
                            mode="lines",
                            name=color,
                            fill="toself",
                        )
                    )
            else:
                print(f"Type {ptype} not available. Try with 'line' or 'bar' types.")

            figure.update_layout(
                width=width,
                height=height,
                polar={"radialaxis": {"range": [min_value, max_value]}},
            )

    return dcc.Graph(id=identifier, figure=figure)
