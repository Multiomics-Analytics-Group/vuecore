import random
from collections import defaultdict
from collections.abc import Hashable, Iterable
from typing import TYPE_CHECKING
from urllib import error

import bs4 as bs
import networkx as nx
import pandas as pd
import requests
from dash import html
from dash.development.base_component import Component
from networkx.readwrite import json_graph

if TYPE_CHECKING:
    from pyvis.network import Network


def check_columns(df: pd.DataFrame, cols: list[str]) -> bool:
    for col in cols:
        if col not in df:
            return False
    return True


def generate_html(network: "Network") -> None:
    """
    This method gets the data structures supporting the nodes, edges,
    and options and updates the pyvis html template holding the visualization.

    :type name_html: str
    """
    # here, check if an href is present in the hover data
    use_link_template = False
    for n in network.nodes:
        title = n.get("title", None)
        if title and "href" in title:
            """
            this tells the template to override default hover
            mechanic, as the tooltip would move with the mouse
            cursor which made interacting with hover data useless.
            """
            use_link_template = True
            break
    template = network.template

    nodes, edges, height, width, options = network.get_network_data()
    network.html = template.render(
        height=height,
        width=width,
        nodes=nodes,
        edges=edges,
        options=options,
        use_DOT=network.use_DOT,
        dot_lang=network.dot_lang,
        widget=network.widget,
        bgcolor=network.bgcolor,
        conf=network.conf,
        tooltip_link=use_link_template,
    )


def append_to_list(mylist: list[object], myappend: object) -> None:
    if isinstance(myappend, list):
        mylist.extend(myappend)
    else:
        mylist.append(myappend)


def neo4j_path_to_networkx(
    paths: list[dict[str, object]], key: str = "path"
) -> nx.Graph:
    nodes = set()
    rels = set()
    for path in paths:
        if key in path:
            relationships = path[key]
            if len(relationships) == 3:
                node1, rel, node2 = relationships
                if "name" in node1:
                    source = node1["name"]
                if "name" in node2:
                    target = node2["name"]

                nodes.update([source, target])
                rels.add((source, target, rel))
    G = nx.Graph()
    G.add_nodes_from(nodes)
    for s, t, label in rels:
        G.add_edge(s, t, label=label)

    return G


def neo4j_schema_to_networkx(schema: list[dict[str, object]]) -> nx.Graph:
    nodes = set()
    rels = set()
    if "relationships" in schema[0]:
        relationships = schema[0]["relationships"]
        for node1, rel, node2 in relationships:
            if "name" in node1:
                source = node1["name"]
            if "name" in node2:
                target = node2["name"]

            nodes.update([source, target])
            rels.add((source, target, rel))
    G = nx.Graph()
    G.add_nodes_from(nodes)
    colors = dict(zip(nodes, get_hex_colors(len(nodes))))
    nx.set_node_attributes(G, colors, "color")
    for s, t, label in rels:
        G.add_edge(s, t, label=label)

    return G


def networkx_to_cytoscape(
    graph: nx.Graph,
) -> tuple[list[dict[str, object]], dict[Hashable, dict[str, object]]]:
    cy_graph = json_graph.cytoscape_data(graph)
    cy_nodes = cy_graph["elements"]["nodes"]
    cy_edges = cy_graph["elements"]["edges"]
    cy_elements = cy_nodes
    cy_elements.extend(cy_edges)
    mouseover_node = dict(graph.nodes(data=True))

    return cy_elements, mouseover_node


def networkx_to_gml(graph: nx.Graph, path: str) -> None:
    nx.write_gml(graph, path)


def networkx_to_neo4j_document(graph: nx.Graph) -> list[dict[str, object]]:
    graph_json = []
    seen_rels = set()
    for n, attr in graph.nodes(data=True):
        rels = defaultdict(list)
        attr.update({"id": n})
        for r in graph[n]:
            edge = graph[n][r]
            edge.update({"id": r})
            if "type" in edge:
                rel_type = edge["type"]
                if "type" in graph.nodes()[r]:
                    edge["type"] = graph.nodes()[r]["type"]
                if (n, r, edge["type"]) not in seen_rels:
                    rels[rel_type].append(edge)
                    seen_rels.update({(n, r, edge["type"]), (r, n, edge["type"])})
                    attr.update(rels)
        graph_json.append(attr)

    return graph_json


def json_network_to_gml(graph_json: dict[str, object], path: str) -> None:
    graph = json_network_to_networkx(graph_json)
    with open(path, "wb") as out:
        nx.write_gml(graph, out)


def networkx_to_graphml(graph: nx.Graph, path: str) -> None:
    nx.write_graphml(graph, path)


def json_network_to_graphml(graph_json: dict[str, object], path: str) -> None:
    graph = json_network_to_networkx(graph_json)
    with open(path, "wb") as out:
        nx.write_graphml(graph, out)


def json_network_to_networkx(graph_json: dict[str, object]) -> nx.Graph:
    graph = json_graph.node_link_graph(graph_json)

    return graph


def get_clustergrammer_link(net: object, filename: str | None = None) -> str:
    try:
        from StringIO import StringIO
    except ImportError:
        from io import StringIO
    clustergrammer_url = "http://amp.pharm.mssm.edu/clustergrammer/matrix_upload/"
    if filename is None:
        file_string = net.write_matrix_to_tsv()
        file_obj = StringIO(file_string)
        if "filename" not in net.dat or net.dat["filename"] is None:
            fake_filename = "Network.txt"
        else:
            fake_filename = net.dat["filename"]
        r = requests.post(clustergrammer_url, files={"file": (fake_filename, file_obj)})
    else:
        with open(filename) as file_obj:
            r = requests.post(clustergrammer_url, files={"file": file_obj})
    link = r.text
    return link


def generator_to_dict(genvar: Iterable[Iterable[Hashable]]) -> dict[Hashable, int]:
    dictvar = {}
    for i, gen in enumerate(genvar):
        dictvar.update({n: i for n in gen})

    return dictvar


def parse_html(html_snippet: str) -> bs.BeautifulSoup:
    html_parsed = bs.BeautifulSoup(html_snippet, "html.parser")

    return html_parsed


def convert_html_to_dash(
    el: str | bs.element.PageElement, style: dict[str, str] | None = None
) -> str | Component:
    ALLOWED_CST = {
        "div",
        "span",
        "a",
        "hr",
        "br",
        "p",
        "b",
        "i",
        "u",
        "s",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "ol",
        "ul",
        "li",
        "em",
        "strong",
        "cite",
        "tt",
        "pre",
        "small",
        "big",
        "center",
        "blockquote",
        "address",
        "font",
        "img",
        "table",
        "tr",
        "td",
        "caption",
        "th",
        "textarea",
        "option",
    }

    def __extract_style(el: bs.element.Tag) -> dict[str, str] | None:
        if not el.attrs.get("style"):
            return None

        return {
            k.strip(): v.strip()
            for k, v in [x.split(": ") for x in el.attrs["style"].split(";") if x != ""]
        }

    if isinstance(el, str):
        return convert_html_to_dash(parse_html(el))
    if isinstance(el, bs.element.NavigableString):
        return str(el)
    else:
        name = el.name
        style = __extract_style(el) if style is None else style
        contents = [convert_html_to_dash(x) for x in el.contents]
        if name.title().lower() not in ALLOWED_CST:
            return contents[0] if len(contents) == 1 else html.Div(contents)
        return getattr(html, name.title())(contents, style=style)


def get_rgb_colors(n: int) -> list[tuple[int, int, int]]:
    colors = []
    r = int(random.random() * 256)
    g = int(random.random() * 256)
    b = int(random.random() * 256)
    step = 256 / n
    for i in range(n):
        r += step
        g += step
        b += step
        r = int(r) % 256
        g = int(g) % 256
        b = int(b) % 256
        colors.append((r, g, b))
    return colors


def get_hex_colors(n: int) -> list[str]:
    initial_seed = 123
    colors = []
    for i in range(n):
        random.seed(initial_seed + i)
        color = f"#{random.randint(0, 0xFFFFFF):06x}"
        colors.append(color)

    return colors


def getMedlineAbstracts(idList: list[str], email_entrez: str) -> pd.DataFrame:
    fields = {
        "TI": "title",
        "AU": "authors",
        "JT": "journal",
        "DP": "date",
        "MH": "keywords",
        "AB": "abstract",
        "PMID": "PMID",
    }
    pubmedUrl = "https://www.ncbi.nlm.nih.gov/pubmed/"
    try:
        # dependency in acore?
        from Bio import Entrez, Medline
    except ImportError as e:
        raise ImportError(
            "Biopython is required to use this function. Please install it using 'pip install biopython'."
        ) from e

    # TODO: This should probably be changed to the email of the person installing ckg?
    Entrez.email = email_entrez

    abstracts = pd.DataFrame()
    try:
        handle = Entrez.efetch(
            db="pubmed", id=idList, rettype="medline", retmode="json"
        )
        records = Medline.parse(handle)
        results = []
        for record in records:
            aux = {}
            for field, value in fields.items():
                if field in record:
                    aux[value] = record[field]
            if "PMID" in aux:
                aux["url"] = pubmedUrl + aux["PMID"]
            else:
                aux["url"] = ""
            results.append(aux)

        abstracts = pd.DataFrame.from_dict(results)
    except error.URLError as e:
        print(f"URLError: Request to Bio.Entrez failed. Error: {e}")
    except error.HTTPError as e:
        print(f"HTTPError: Request to Bio.Entrez failed. Error: {e}")
    except (TypeError, ValueError, KeyError) as e:
        print(f"Request to Bio.Entrez failed. Error: {e}")

    return abstracts
