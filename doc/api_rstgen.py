"""Generate API reference pages from the ``ansys.fluent.core`` package tree."""

from pathlib import Path
import shutil

from ansys.fluent.core import FluentVersion

DOC_DIR = Path(__file__).resolve().parent
SOURCE_PACKAGE = DOC_DIR.parent / "src" / "ansys" / "fluent" / "core"
API_DIR = DOC_DIR / "source" / "api"
PACKAGE_NAME = "ansys.fluent.core"
SKIP_DIRECTORIES = {
    "__pycache__",
    "api_tree",
    "docs",
    "codegen",
    "examples",
    "expressions",
    "generated",
    "rest",
    "services",
    "ui",
    "utils",
    "function",
}
SKIP_FILES = {
    "settings_builtin_bases",
    "settings_builtin_data",
    "settings_external",
    "meshing_workflow_old",
    "rpvars",
    "workflow_old",
    "workflow",
}

# Modules documented on standalone pages that are reachable through
# cross-references from docstrings but kept out of the API reference toctree.
HIDDEN_MODULES = (
    "ansys.fluent.core.workflow",
    "ansys.fluent.core.services.events",
    "ansys.fluent.core.services.monitors",
    "ansys.fluent.core.services.health_check",
    "ansys.fluent.core.services.application_runtime",
    "ansys.fluent.core.services.scheme_interpreter",
    "ansys.fluent.core.rpvars",
)


DETAIL_MODULES = {
    "ansys.fluent.core.meshing.meshing_workflow",
    "ansys.fluent.core.solver.error_message",
    "ansys.fluent.core.solver.flobject",
    "ansys.fluent.core.solver.flunits",
}


def _write_common_options(rst_file, module_name):
    excluded = "__weakref__, __dict__"
    if module_name in {
        "ansys.fluent.core.execution.session.session",
        "ansys.fluent.core.meshing",
        "ansys.fluent.core.solver",
    }:
        # Document the using() aliases only at their canonical execution entry.
        excluded += ", using"
    if module_name == "ansys.fluent.core.solver":
        excluded += ", Solver, SolverAero, SolverIcing, SolverLite, PrePost"
    rst_file.write(
        "    :members:\n"
        "    :show-inheritance:\n"
        "    :undoc-members:\n"
        f"    :exclude-members: {excluded}\n"
        "    :special-members: __init__, __new__\n"
        "    :autosummary:\n"
    )


def _write_api_page(rst_file, module_name):
    rst_file.write(f".. _ref_{module_name.replace('.', '_')}:\n\n")
    rst_file.write(f"{module_name}\n{'=' * len(module_name)}\n\n")
    rst_file.write(f".. automodule:: {module_name}\n")
    _write_common_options(rst_file, module_name)


def _module_name(source_path):
    relative_path = source_path.relative_to(SOURCE_PACKAGE).with_suffix("")
    return ".".join((PACKAGE_NAME, *relative_path.parts))


def _package_name(source_path):
    relative_path = source_path.relative_to(SOURCE_PACKAGE)
    if not relative_path.parts:
        return PACKAGE_NAME
    return ".".join((PACKAGE_NAME, *relative_path.parts))


def _documented_children(source_path):
    children = []
    for child in source_path.iterdir():
        if (
            child.name in SKIP_DIRECTORIES
            or child.name.startswith((".", "_"))
            or child.stem in SKIP_FILES
        ):
            continue
        if child.is_dir() or (child.suffix == ".py" and child.name != "__init__.py"):
            children.append(child)
    return sorted(children, key=lambda path: (not path.is_dir(), path.name))


def _write_module_page(source_path):
    module_name = _module_name(source_path)
    output_path = API_DIR / source_path.relative_to(SOURCE_PACKAGE).with_suffix(".rst")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf8") as rst_file:
        if module_name in DETAIL_MODULES:
            rst_file.write(":orphan:\n\n")
        _write_api_page(rst_file, module_name)


def _write_hidden_pages():
    """Write orphan API pages reachable via cross-reference but not via the toctree.

    Each page carries the standard ``ref_<dotted_module>`` label so docstrings can
    link to it with ``:ref:``, while the ``:orphan:`` marker keeps it out of the
    API reference toctree.
    """
    output_directory = API_DIR / "hidden"
    output_directory.mkdir(parents=True, exist_ok=True)
    for module_name in HIDDEN_MODULES:
        output_path = output_directory / f"{module_name.replace('.', '_')}.rst"
        with output_path.open("w", encoding="utf8") as rst_file:
            rst_file.write(":orphan:\n\n")
            _write_api_page(rst_file, module_name)


def _write_package_index(source_path):
    package_name = _package_name(source_path)
    relative_path = source_path.relative_to(SOURCE_PACKAGE)
    output_directory = API_DIR / relative_path
    output_directory.mkdir(parents=True, exist_ok=True)
    index_name = (
        f"{source_path.name}_contents.rst"
        if relative_path.parts
        else "api_contents.rst"
    )
    output_path = output_directory / index_name

    with output_path.open("w", encoding="utf8") as rst_file:
        if package_name == "ansys.fluent.core.meshing":
            rst_file.write(
                ".. _ref_ansys_fluent_core_meshing:\n\n"
                f"{package_name}\n{'=' * len(package_name)}\n\n"
                f".. py:module:: {package_name}\n\n"
                "Choose a :ref:`meshing session <ref_ansys_fluent_core_meshing_session>` "
                "from ``ansys.fluent.core.meshing.session``. Use ``Meshing`` if you "
                "want to switch to solution mode in the same process, or ``PureMeshing`` "
                "if solving takes place in a separate process.\n\n"
                "Start with the :ref:`meshing workflows guide <ref_meshing_guide>` "
                "to generate a mesh using session methods. For details, see the "
                ":ref:`workflow objects <ref_ansys_fluent_core_meshing_meshing_workflow>` "
                "or the :doc:`workflow constructors <workflow_constructors>`.\n"
            )
            with (output_directory / "workflow_constructors.rst").open(
                "w", encoding="utf8"
            ) as detail:
                detail.write(
                    ":orphan:\n\nWorkflow constructors\n=====================\n\n"
                )
                detail.write(f".. currentmodule:: {package_name}\n\n")
                for name in (
                    "WatertightMeshing",
                    "FaultTolerantMeshing",
                    "TwoDimensionalMeshing",
                    "TopologyBasedMeshing",
                    "CreateMeshingWorkflow",
                    "LoadMeshingWorkflow",
                ):
                    detail.write(f".. autoclass:: {name}\n\n")
        elif package_name == "ansys.fluent.core.solver":
            rst_file.write(
                ".. _ref_ansys_fluent_core_solver:\n\n"
                f"{package_name}\n{'=' * len(package_name)}\n\n"
                "Start at the :ref:`solver settings root <ref_root>`. Each solver "
                "session object exposes this hierarchy through its ``settings`` "
                "attribute. For example, if your session is named ``solver_session``, "
                "use ``solver_session.settings``. "
                "Use it to set up a case, run a calculation, and inspect results.\n\n"
                "To start Fluent, choose a :ref:`solver session "
                "<ref_ansys_fluent_core_solver_session>`. For a worked introduction, "
                "see the :ref:`solver settings guide <ref_solver_settings_guide>`.\n\n"
                "If you know the setting you need, look it up in the "
                ":doc:`direct-access settings catalog <settings_classes>`. "
                "For settings object types, units, or error messages, see "
                ":doc:`flobject`, :doc:`flunits`, or :doc:`error_message`.\n"
            )
            with (output_directory / "settings_classes.rst").open(
                "w", encoding="utf8"
            ) as detail:
                detail.write(
                    ":orphan:\n\n.. _ref_solver_settings_classes:\n\n"
                    "Direct-access settings classes\n==============================\n\n"
                    f".. automodule:: {package_name}\n"
                )
                _write_common_options(detail, package_name)
        elif package_name in {
            "ansys.fluent.core.meshing.session",
            "ansys.fluent.core.solver.session",
        }:
            rst_file.write(
                f".. _ref_{package_name.replace('.', '_')}:\n\n"
                f"{package_name}\n{'=' * len(package_name)}\n\n"
                f".. automodule:: {package_name}\n    :no-members:\n"
            )
        else:
            _write_api_page(rst_file, package_name)
        rst_file.write("\n.. toctree::\n")
        rst_file.write("    :maxdepth: 2\n")
        rst_file.write("    :hidden:\n\n")

        for child in _documented_children(source_path):
            if _module_name(child) in DETAIL_MODULES:
                continue
            if child.is_dir():
                rst_file.write(f"    {child.name}/{child.name}_contents\n")
            else:
                rst_file.write(f"    {child.stem}\n")

        rst_file.write("\n")


def _generate_package_tree(source_path):
    if source_path != SOURCE_PACKAGE:
        _write_package_index(source_path)
    for child in _documented_children(source_path):
        if child.is_dir():
            _generate_package_tree(child)
        else:
            _write_module_page(child)


def _write_api_index():
    version = FluentVersion.current_release()
    output_path = API_DIR / "api_contents.rst"
    with output_path.open("w", encoding="utf8") as rst_file:
        rst_file.write(
            ".. _ref_api:\n\n"
            "API reference\n"
            "=============\n\n"
            f"This API reference corresponds to {version}. PyFluent maintains strong "
            "backward compatibility guarantees, so scripts targeting older Ansys "
            "versions are expected to work without modification.\n\n"
            "This is PyFluent's class and function reference. Please refer to the "
            ":ref:`ref_user_guide` for full guidelines on their use.\n\n"
            "The package tree starts at ``ansys.fluent.core``. Choose a package "
            "in the sidebar or start with one of the interfaces below.\n\n"
            "Meshing mode\n"
            "------------\n\n"
            "Choose a :ref:`meshing session <ref_ansys_fluent_core_meshing_session>` "
            "(``Meshing`` or ``PureMeshing``) and "
            "follow the :ref:`meshing workflows guide <ref_meshing_guide>` to "
            "generate a mesh. For mesh queries, see the "
            ":ref:`meshing utilities <ref_meshing_datamodel_meshing_utilities>`.\n\n"
            "Solution mode\n"
            "-------------\n\n"
            "Choose a :ref:`solver session <ref_ansys_fluent_core_solver_session>`, "
            "such as ``Solver`` for a standard calculation or ``PrePost`` for setup "
            "and postprocessing. Use its :ref:`settings root <ref_root>` to configure "
            "the case and :ref:`MonitorsManager <ref_monitor_manager>` to read "
            "streamed samples. See the :ref:`solver settings guide <ref_solver_settings_guide>` "
            "for examples.\n\n"
            ".. toctree::\n"
            "    :maxdepth: 2\n"
            "    :hidden:\n\n"
        )
        for child in _documented_children(SOURCE_PACKAGE):
            if child.is_dir():
                rst_file.write(f"    {child.name}/{child.name}_contents\n")
            else:
                rst_file.write(f"    {child.stem}\n")
        rst_file.write("    monitor_manager\n")


def _write_monitor_manager_page():
    (API_DIR / "monitor_manager.rst").write_text(
        ".. _ref_monitor_manager:\n\n"
        "MonitorsManager\n"
        "===============\n\n"
        ".. autoclass:: ansys.fluent.core.services.streaming_services.monitor_streaming.MonitorsManager\n"
        "    :members:\n"
        "    :inherited-members:\n",
        encoding="utf8",
    )


def generate():
    """Generate the API RST tree from the Python source tree.

    Raises:
        FileNotFoundError: If the source Python package directory does not exist.
    """
    if not SOURCE_PACKAGE.is_dir():
        raise FileNotFoundError(f"Python package not found: {SOURCE_PACKAGE}")

    if API_DIR.exists():
        shutil.rmtree(API_DIR)
    API_DIR.mkdir(parents=True)
    _write_api_index()
    _generate_package_tree(SOURCE_PACKAGE)
    _write_hidden_pages()
    _write_monitor_manager_page()


if __name__ == "__main__":
    generate()
