import importlib

import vuecore


def exported_names(package_name: str) -> list[str]:
    package = importlib.import_module(package_name)
    return getattr(package, "__all__", [])


# Public API: functions the documentation notebooks call are reachable from
# vuecore.__all__, directly or through the __all__ of a listed submodule.


def test_decomposition_is_listed_in_root_all():
    # Given the root package
    root_exports = exported_names("vuecore")

    # When the decomposition module's own exports are read
    decomposition_exports = exported_names("vuecore.decomposition")

    # Then the module is listed and exports both plotting functions
    assert "decomposition" in root_exports
    assert "pca_grid" in decomposition_exports
    assert "plot_explained_variance" in decomposition_exports


def test_regulation_helpers_are_exported_by_differential_regulation():
    # Given the root package lists differential_regulation
    assert "differential_regulation" in exported_names("vuecore")

    # When the subpackage's exports are read
    exports = exported_names("vuecore.differential_regulation")

    # Then the helpers the documentation uses are exported and importable
    assert "assign_regulation" in exports
    assert "label_top_n" in exports
    from vuecore.differential_regulation import assign_regulation, label_top_n

    assert callable(assign_regulation)
    assert callable(label_top_n)


def test_legacy_viz_module_stays_out_of_root_all():
    # Given the root package
    # When its exports are read
    root_exports = vuecore.__all__

    # Then the legacy Dash module is not part of the public surface
    assert "viz" not in root_exports
