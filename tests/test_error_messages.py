from unittest import mock

import plotly.graph_objects as go
import pytest
import requests
from vuecore import EngineType, PlotType
from vuecore.engines import registry
from vuecore.engines.plotly.saver import save
from vuecore.linkers import get_clustergrammer_link
from vuecore.viz import save_DASH_plot


class FakeNetwork:
    dat = {"filename": None}

    def write_matrix_to_tsv(self) -> str:
        return "a\tb\n1\t2\n"


def test_get_builder_lists_what_is_registered_and_hides_the_keyerror():
    # Given an empty builder registry
    with mock.patch.dict(registry.PLOT_BUILDERS, {}, clear=True):
        # When asking for a builder that is not registered
        with pytest.raises(ValueError) as error:
            registry.get_builder(PlotType.SCATTER, EngineType.PLOTLY)

    # Then the message lists registered engines and the cause is not chained
    assert "Registered engines: []" in str(error.value)
    assert error.value.__suppress_context__


def test_get_saver_lists_engines_with_a_saver():
    # Given an empty saver registry
    with mock.patch.dict(registry.PLOT_SAVERS, {}, clear=True):
        # When asking for a saver that is not registered
        with pytest.raises(ValueError) as error:
            registry.get_saver(EngineType.PLOTLY)

    # Then the message lists the engines that do have one
    assert "Engines with a registered saver: []" in str(error.value)


def test_save_includes_the_underlying_reason_for_an_unsupported_format(tmp_path):
    # Given a figure and a file with an unsupported extension
    target = tmp_path / "plot.xyz"

    # When saving it
    with pytest.raises(RuntimeError) as error:
        save(go.Figure(), str(target))

    # Then the top-level message names the file and the reason
    assert str(target) in str(error.value)
    assert "Unsupported file format: '.xyz'" in str(error.value)


def test_save_dash_plot_rejects_an_unsupported_format(tmp_path):
    # Given an unsupported plot format
    # When saving
    with pytest.raises(ValueError) as error:
        save_DASH_plot(go.Figure(), "plot", plot_format="gif", directory=str(tmp_path))

    # Then the message lists the supported formats
    assert "'gif'" in str(error.value)
    assert "svg, pdf, png, jpeg, jpg, json" in str(error.value)


def test_save_dash_plot_raises_a_runtime_error_naming_the_file(tmp_path):
    # Given the image export fails
    with mock.patch("vuecore.viz.pio.write_image", side_effect=OSError("disk full")):
        # When saving
        with pytest.raises(RuntimeError) as error:
            save_DASH_plot(
                go.Figure(), "plot", plot_format="png", directory=str(tmp_path)
            )

    # Then the message names the file and format, and chains the cause
    assert "plot.png" in str(error.value)
    assert "disk full" in str(error.value)
    assert isinstance(error.value.__cause__, OSError)


def test_clustergrammer_link_reports_an_error_status_with_the_url():
    # Given the server answers with an error status
    response = requests.Response()
    response.status_code = 503
    with mock.patch("vuecore.linkers.requests.post", return_value=response):
        # When requesting a link
        with pytest.raises(RuntimeError) as error:
            get_clustergrammer_link(FakeNetwork())

    # Then the message names the URL and the status
    assert "amp.pharm.mssm.edu" in str(error.value)
    assert "503" in str(error.value)


def test_clustergrammer_link_uses_a_timeout_and_reports_a_timeout():
    # Given the request times out
    with mock.patch(
        "vuecore.linkers.requests.post", side_effect=requests.Timeout("too slow")
    ) as post:
        # When requesting a link
        with pytest.raises(RuntimeError) as error:
            get_clustergrammer_link(FakeNetwork())

    # Then a timeout was passed and the message names the URL
    assert post.call_args.kwargs["timeout"] == 30
    assert "amp.pharm.mssm.edu" in str(error.value)


def test_clustergrammer_link_names_a_missing_file(tmp_path):
    # Given a file that does not exist
    missing = tmp_path / "matrix.tsv"

    # When requesting a link for it
    with pytest.raises(FileNotFoundError) as error:
        get_clustergrammer_link(FakeNetwork(), filename=str(missing))

    # Then the message names the file
    assert str(missing) in str(error.value)
