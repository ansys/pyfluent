"""Provide a module to generate the documentation classes for Fluent settings tree.
Running this module generates a .rst files for the Fluent.

settings classes. The out is placed at:
- doc/source/api/solver/_autosummary/settings
Process
-------
    - Collect every access path from ``root`` to each class (``paths_dict``) and
      the classes that get pages (``subtree_names``).
    - Recursively generate one rst file per class, starting at ``root`` or at the
      start path given on the command line.
    -- Each page gets a label for ``:ref:`` links, an optional deprecation notice,
       an Access section, and an autoclass directive.
    -- Attributes, methods, and arguments are tables of links to child pages.
    -- The Examples section shows usage through the first access path.
    -- ``root`` also gets a collapsible tree of its settings.
    - Write the deprecated APIs table after all pages are generated.
Usage
-----
python <path to settings_rstgen.py>
"""

import importlib
import logging
import os
from pathlib import Path
import sys

from deprecated_apis import PYFLUENT_DEPRECATED_DATA

from ansys.fluent.core import config
from ansys.fluent.core.solver.flobject import (
    Action,
    BaseCommand,
    ListObject,
    NamedObject,
    SettingsBase,
    _NamedObjectCommandBase,
)
from ansys.fluent.core.utils.fluent_version import (
    AnsysVersionNotFound,
    FluentVersion,
    get_version_for_file_name,
)

logger = logging.getLogger("pyfluent.settings_api")


rst_list = []
deprecated_class_version = {}
# class __name__ -> list of (path segments, ancestor classes) from ``root``.
paths_dict = {}
# class __name__ values that have generated pages.
subtree_names = set()
# Class whose page hosts the collapsible settings tree.
tree_root = None


def _generate_table_for_rst(r, data_dict=None):
    """Write a simple RST table from ``data_dict``, using its first item as header."""
    if data_dict is None:
        data_dict = {}
    # Get dimensions for columns
    key_max = len(max(data_dict.keys(), key=len))
    val_max = len(max(data_dict.values(), key=len))
    col_gap = 3
    total = key_max + val_max + col_gap
    # Top border
    r.write(f'{"="*key_max}{" "*col_gap}{"="*val_max}\n\n')
    header = True
    for key, value in data_dict.items():
        if header:
            # Write header and border
            r.write(f'{key}{" "*(total-len(key)-len(value))}{value}\n\n')
            r.write(f'{"="*key_max}{" "*col_gap}{"="*val_max}\n')
            header = False
        else:
            # actual data
            r.write(f'{key}{" "*(total-len(key)-len(value))}{value}\n\n')
    # Bottom border
    r.write(f'{"="*key_max}{" "*col_gap}{"="*val_max}\n\n')


# Ordered list of attribute names that hold iterable child collections.
_CHILD_LIST_ATTRS = ("child_names", "command_names", "argument_names")
# Argument class name -> the command it belongs to, filled while walking the tree.
argument_owner = {}


def _write_common(initial_param, r, cls, attr, names=None):
    """Write a summary table of the children named by ``attr``.

    Each row links to the child's page and uses the first line of its docstring
    as the summary. ``names`` overrides the names read from ``attr``.
    """
    data_dict = {initial_param: "Summary"}
    for child in getattr(cls, attr) if names is None else names:
        child_cls = cls._child_classes[child]
        ref_string = f":ref:`{child} <{child_cls.__name__}>`"
        data_dict[ref_string] = child_cls.__doc__.strip("\n").split("\n")[0]
    _generate_table_for_rst(r, data_dict)


def _named_object_command_base(cls):
    """Return the shared named-object command base of ``cls``, or None.

    Commands from this base are written once on a common page rather than on
    every named-object page.
    """
    return next(
        (
            base
            for base in cls.__bases__
            if base is not _NamedObjectCommandBase
            and issubclass(base, _NamedObjectCommandBase)
        ),
        None,
    )


def _child_items(cls):
    """Yield (path segment, child class) pairs for the children of a settings class."""
    for name in getattr(cls, "child_names", []):
        yield name, cls._child_classes[name]
    for name in getattr(cls, "command_names", []):
        yield name, cls._child_classes[name]
    if hasattr(cls, "child_object_type"):
        segment = "<index>" if issubclass(cls, ListObject) else "<name>"
        yield segment, getattr(cls, "child_object_type")


def _collect_paths(cls, segments, chain):
    """Record every path from ``root`` to ``cls`` with its ancestor classes."""
    entries = paths_dict.setdefault(cls.__name__, [])
    if any(known_segments == tuple(segments) for known_segments, _ in entries):
        return
    entries.append((tuple(segments), tuple(chain)))
    for segment, child in _child_items(cls):
        _collect_paths(child, [*segments, segment], [*chain, child])


def _collect_subtree(cls):
    """Record the classes that will have generated pages under ``cls``."""
    if cls.__name__ in subtree_names:
        return
    subtree_names.add(cls.__name__)
    for _, child in _child_items(cls):
        _collect_subtree(child)


def _page_label(cls):
    """Return the RST label for ``cls``'s page. The root page uses ``ref_root``."""
    return "ref_root" if cls._python_name == "root" else cls.__name__


def _settings_usage(segments):
    """Return the copyable usage path, e.g. ``solver_session.settings.setup.models``."""
    return ".".join(["solver_session", "settings", *segments[1:]])


def _write_search_meta(r, cls):
    """Add full dotted paths, including immediate children, to the search keywords."""
    keywords = []
    for segments, _ in paths_dict.get(cls.__name__, []):
        usage = _settings_usage(segments)
        dotted = ".".join(segments[1:])
        keywords.append(usage)
        if dotted:
            keywords.append(dotted)
        for name in getattr(cls, "child_names", []):
            keywords.append(f"{usage}.{name}")
            if dotted:
                keywords.append(f"{dotted}.{name}")
    if keywords:
        r.write(f".. meta::\n   :keywords: {', '.join(dict.fromkeys(keywords))}\n\n")


def _summary(cls):
    """Return the first docstring line of ``cls`` without RST markup characters."""
    text = (cls.__doc__ or "").strip().split("\n")[0].strip()
    return text.replace("*", "").replace("`", "")


def _sorted(cls, attr):
    """Return the names in ``cls.<attr>`` sorted, or an empty list if absent."""
    return sorted(getattr(cls, attr, None) or [])


def _access(segments):
    """Return the copyable access path, e.g. ``solver_session.settings.setup``."""
    text = "solver_session.settings"
    # ``<name>`` and ``<index>`` placeholders become the Python subscript forms.
    for segment in segments[1:]:
        if segment == "<name>":
            text += '["name"]'
        elif segment == "<index>":
            text += "[0]"
        else:
            text += f".{segment}"
    return text


def _access_links(segments, chain):
    """Return the access path as RST, linking each object to its own page."""

    def link(text, ancestor):
        if ancestor.__name__ in subtree_names:
            return f":ref:`{text} <{_page_label(ancestor)}>`"
        return f"``{text}``"

    # Each piece is joined with a backslash-space escape where needed, so RST
    # does not merge adjacent inline markup such as a link and a subscript.
    pieces = [link("solver_session.settings", chain[0])]
    for segment, ancestor in zip(segments[1:], chain[1:]):
        if segment == "<name>":
            pieces.append('\\ ``["name"]``')
        elif segment == "<index>":
            pieces.append("\\ ``[0]``")
        else:
            pieces.append(".\\ " + link(segment, ancestor))
    return "".join(pieces)


def _write_access(r, cls, entries=None):
    """Write the Access section listing the navigable access paths of ``cls``.

    Writes an ``<cls>_access`` label that other pages link to. At most
    ``_MAX_LISTED`` paths are listed.
    """
    if entries is None:
        entries = paths_dict.get(cls.__name__, [])
    if not entries:
        return
    shown = entries[:_MAX_LISTED]
    r.write(f".. _{cls.__name__}_access:\n\n")
    r.write(".. rubric:: Access\n\n")
    for segments, chain in shown:
        r.write(f"* {_access_links(segments, chain)}\n")
    r.write("\n")


# Depth of nested dropdowns in the settings tree on the root page.
_TREE_MAX_DEPTH = 3
# Maximum access paths listed in one Access section.
_MAX_LISTED = 10
# Shared note for every Example/Examples section.
_EXAMPLE_CAVEAT = (
    "Certain arguments cannot be combined. Refer to this section to see each "
    "argument's expected value and data type."
)
FILE_HINTS = (
    ("journal", "journal.jou"),
    ("mesh", "mesh.msh.h5"),
    ("pdf", "report.pdf"),
    ("macro", "macro.scm"),
    ("image", "image.png"),
    ("data", "data-file-name"),
    ("case", "case.cas.h5"),
)
FILE_TYPES = {"Filename", "FileName", "FilenameList", "FileNameList"}
LIST_TYPES = {"StringList", "FilenameList", "FileNameList", "RealList", "IntegerList"}


def _file_hint(name):
    """Return an example file name whose key appears in ``name``, else ``file-name``."""
    for key, hint in FILE_HINTS:
        if key in name:
            return hint
    return "file-name"


def _value(name, child, command=""):
    """Return (literal, note) for an example value of a setting.

    ``command`` is the enclosing command name, used to pick file hints
    (e.g. ``read_journal`` takes a journal file).
    """
    names = {base.__name__ for base in child.__mro__}
    allowed = getattr(child, "_static_allowed_values", None)
    note = ""
    if allowed:
        literal = f'"{allowed[0]}"'
        note = "one of: " + ", ".join(allowed)
    elif names & {"Boolean", "BooleanList"}:
        literal = "True"
    elif names & {"Integer", "IntegerList"}:
        literal = "1"
    elif names & {"Real", "RealList"}:
        literal = "1.0"
    elif "RealVector" in names:
        literal = "[1.0, 0.0, 0.0]"
    elif names & FILE_TYPES:
        hint = _file_hint(f"{command} {name}")
        literal = f'"{hint}"'
    else:
        literal = '"name"'
    if names & LIST_TYPES and not literal.startswith("["):
        literal = f"[{literal}]"
    return literal, note


def _is_value(child):
    """Return True for a leaf setting that holds a value, not a container or action."""
    return (
        issubclass(child, SettingsBase)
        and not issubclass(child, Action)
        and not getattr(child, "child_names", None)
        and not hasattr(child, "child_object_type")
    )


def _args(cmd_cls):
    """Return the ``name=value`` argument string and the ``#`` notes for a command.

    Notes list the allowed values of arguments that have a fixed set of choices.
    """
    parts, notes = [], []
    for arg in getattr(cmd_cls, "argument_names", []):
        literal, note = _value(arg, cmd_cls._child_classes[arg], cmd_cls.__name__)
        parts.append(f"{arg}={literal}")
        if note:
            notes.append(f"# {arg}: {note}")
    return ", ".join(parts), notes


def _example_note(cls, entries):
    """Return the example caveat, linking to Access when there are several paths."""
    if len(entries) < 2:
        return _EXAMPLE_CAVEAT
    return (
        f"{_EXAMPLE_CAVEAT} One access path is used here for brevity, but the same "
        f"syntax applies to all :ref:`access paths <{cls.__name__}_access>` "
        "listed above."
    )


def _example(r, lines, note):
    """Write an Example section with ``note`` and ``lines`` as a Python code block.

    The heading is "Examples" when there is more than one statement. Comment-only
    lines do not count.
    """
    statements = [
        line for line in lines if line.strip() and not line.lstrip().startswith("#")
    ]
    title = "Examples" if len(statements) > 1 else "Example"
    r.write(
        f".. rubric:: {title}\n\n.. note::\n\n   {note}\n\n"
        ".. code-block:: python\n\n"
    )
    for line in lines:
        r.write(f"   {line}\n" if line else "\n")
    r.write("\n")


def _with_gap(lines, extra):
    """Append ``extra`` to ``lines``, with a blank line between when both exist."""
    if lines and extra:
        lines.append("")
    lines.extend(extra)
    return lines


def _write_named(r, cls, usage):
    """Write the Named objects or Items heading and return its example lines."""
    if issubclass(cls, NamedObject):
        r.write(".. rubric:: Named objects\n\n")
        return [f"names = {usage}.get_object_names()", f'{usage}["name"]']
    if issubclass(cls, ListObject):
        r.write(".. rubric:: Items\n\n")
        return [f"{usage}[0]"]
    return []


def _write_methods(r, cls, usage, commands):
    """Write the Methods table for ``commands`` and return their example lines."""
    if not commands:
        return []
    r.write(".. rubric:: Methods\n\n")
    _write_common("Method", r, cls, "command_names", commands)
    lines = []
    for command in commands:
        args, notes = _args(cls._child_classes[command])
        lines.extend(notes)
        lines.append(f"{usage}.{command}({args})")
        lines.append("")
    return lines[:-1]


def _write_body(r, cls, usage, shared=(), show_attributes=True):
    """Write the Attributes, Methods, and Arguments sections of ``cls``.

    Commands in ``shared`` are skipped because they live on the common page.
    Returns the example lines for the body. The attributes are shown only
    when ``show_attributes`` is True.
    """
    lines = []
    children = _sorted(cls, "child_names") if show_attributes else []
    if children:
        r.write(".. rubric:: Attributes\n\n")
        _write_common("Attribute", r, cls, "child_names", children)
        values = []
        for name in children:
            child = cls._child_classes[name]
            if _is_value(child):
                literal, note = _value(name, child)
                comment = f"  # {note}" if note else ""
                values.append(f"{usage}.{name} = {literal}{comment}")
        _with_gap(lines, values)
    commands = [name for name in _sorted(cls, "command_names") if name not in shared]
    _with_gap(lines, _write_methods(r, cls, usage, commands))
    if getattr(cls, "argument_names", None):
        r.write(".. rubric:: Arguments\n\n")
        _write_common(
            "Argument", r, cls, "argument_names", _sorted(cls, "argument_names")
        )
        args, notes = _args(cls)
        _with_gap(lines, [*notes, f"{usage}({args})"])
    return lines


def _write_tree_level(r, cls, level, indent, show_summary=False):
    """Write children alphabetically: dropdowns for branches, bullets for leaves."""
    pending_leaves = []
    # Leaves are batched so consecutive bullets form a single RST list.

    def flush_leaves():
        if pending_leaves:
            r.write("".join(f"{indent}* {leaf}\n" for leaf in pending_leaves) + "\n")
            pending_leaves.clear()

    for name in _sorted(cls, "child_names"):
        child = cls._child_classes[name]
        summary = _summary(child)
        if level <= _TREE_MAX_DEPTH and getattr(child, "child_names", None):
            flush_leaves()
            title = name.replace("_", r"\_")
            if show_summary and summary:
                title = f"{title} — {summary}"
            r.write(f"{indent}.. dropdown:: {title}\n\n")
            if summary and not show_summary:
                r.write(f"{indent}   {summary}\n\n")
            r.write(f"{indent}   :ref:`Open {name} <{_page_label(child)}>`\n\n")
            _write_tree_level(r, child, level + 1, indent + "   ", show_summary)
        else:
            text = f":ref:`{name} <{_page_label(child)}>`"
            pending_leaves.append(f"{text} — {summary}" if summary else text)
    flush_leaves()


def _write_collapsible_tree(r, cls, show_summary=False):
    """Write a collapsible, three-level tree of the settings under ``cls``.

    With ``show_summary``, each dropdown title carries its summary so it is visible
    without expanding the dropdown.
    """
    if not getattr(cls, "child_names", None):
        return
    r.write(".. rubric:: Settings\n\n")
    r.write(
        "Click the arrow beside a name to expand it. "
        "Names shown as bullets have no sub-settings.\n\n"
    )
    r.write(".. container:: settings-tree\n\n")
    _write_tree_level(r, cls, 1, "   ", show_summary)


def _process_autodoc_bases(app, name, obj, options, bases):
    """Rewrite a generic base such as ``Dict[Child]`` to link to the Python names.

    Connected to ``autodoc-process-bases``. Only bases whose type arguments include
    ``child_object_type`` are changed.
    """
    child_type = getattr(obj, "child_object_type", None)
    if child_type is None:
        return

    child_name = getattr(child_type, "_python_name", None)
    if not child_name:
        return

    child_ref = f"{child_type.__module__}.{child_type.__name__}"
    for index, base in enumerate(bases):
        if child_type not in getattr(base, "__args__", ()):
            continue
        origin = getattr(base, "__origin__", None)
        if origin is None:
            continue
        origin_ref = f"{origin.__module__}.{origin.__qualname__}"
        bases[index] = (
            f":py:class:`{origin.__name__} <{origin_ref}>`\\ "
            f"[:py:class:`{child_name} <{child_ref}>`\\ ]"
        )


def _write_rst_header(
    r,
    cls,
    cls_name,
    cls_orig_name,
    version,
    current_path,
):
    """Write the page header: label, title, deprecation notice, and Access section.

    The title is the Python name. The root page is titled "Settings APIs". The
    ``autoclass`` directive is omitted for the tree root, which only hosts the tree.
    """
    title = cls_orig_name
    r.write(":orphan:\n")
    # Hide the right-hand "On this page" secondary sidebar on settings pages.
    r.write(":html_theme.sidebar_secondary.remove:\n\n")
    _write_search_meta(r, cls)
    # ``root`` used to create a hyperlink for settings API
    if cls_orig_name == "root":
        r.write(f".. _ref_{cls_name}:\n\n")
    else:
        r.write(f".. _{cls_name}:\n\n")
    if cls_orig_name == "root":
        title = "Settings APIs"
    r.write(f"{title}\n")
    r.write(f'{"="*(len(title))}\n\n')
    deprecated = getattr(cls, "_deprecated_version", None)
    if deprecated:
        try:
            pyfluent_fluent_version = FluentVersion(float(cls._deprecated_version))
        except AnsysVersionNotFound as ex:
            logger.debug(ex)
            pyfluent_fluent_version = FluentVersion.minimum_supported()
            logger.debug(
                f"Using minimum supported version {pyfluent_fluent_version} instead of {cls._deprecated_version} for deprecated class {cls_name}."
            )
        release_version = str(pyfluent_fluent_version)
        r.write(f".. deprecated:: {release_version}\n\n")
        deprecated_class_version.update({current_path: (cls_name, release_version)})
    # The tree root page has no autoclass. It only hosts the settings tree.
    if cls is not tree_root:
        _write_access(r, cls, paths_dict.get(cls.__name__, []))
        r.write(
            f".. autoclass:: ansys.fluent.core.generated.v{version}.solver.settings.{cls_name}\n"
        )
        if _named_object_command_base(cls):
            r.write("   :show-inheritance:\n")
        r.write("\n")


def _write_rst_body(r, cls, cls_name):
    """Write the page body: the Example section built from the class's usage lines.

    The usage path comes from the first access path. Nothing is written when there
    are no example lines.
    """
    entries = paths_dict.get(cls.__name__, [])
    usage = _access(entries[0][0]) if entries else "solver_session.settings"
    command_base = _named_object_command_base(cls)
    shared = set(command_base.command_names) if command_base else set()
    lines = _write_body(r, cls, usage, shared, show_attributes=cls.__name__ != "root")
    owner = argument_owner.get(cls.__name__)
    if owner is not None and not entries and paths_dict.get(owner.__name__):
        args, notes = _args(owner)
        lines = _with_gap(
            lines,
            [*notes, f"{_access(paths_dict[owner.__name__][0][0])}({args})"],
        )
    if (
        issubclass(cls, BaseCommand)
        and entries
        and not getattr(cls, "argument_names", None)
    ):
        args, notes = _args(cls)
        lines = _with_gap(lines, [*notes, f"{usage}({args})"])
    if _is_value(cls) and entries:
        literal, note = _value(cls_name, cls)
        comment = f"  # {note}" if note else ""
        lines = _with_gap(lines, [f"{usage} = {literal}{comment}"])
    lines = _with_gap(lines, _write_named(r, cls, usage))
    if lines:
        _example(r, lines, _example_note(cls, entries))


def _recurse_rst_children(rst_dir, cls, version, current_path):
    """Write the shared named-object commands page once, then recurse into children.

    ``argument_owner`` records which command each argument class belongs to, so
    argument pages can show the parent command's usage.
    """
    base = _named_object_command_base(cls)
    if base:
        rstpath = os.path.normpath(os.path.join(rst_dir, base.__name__ + ".rst"))
        if rstpath not in rst_list:
            with open(rstpath, "w", encoding="utf-8") as r:
                r.write(f":orphan:\n\n.. _named_object_commands_{base.__name__}:\n\n")
                r.write("Common named-object methods\n===========================\n\n")
                r.write(
                    f".. autoclass:: ansys.fluent.core.generated.v{version}."
                    f"solver.settings.{base.__name__}\n\n"
                )
                r.write(".. rubric:: Methods\n\n")
                _write_common("Method", r, base, "command_names")
            rst_list.append(rstpath)
    for attr in _CHILD_LIST_ATTRS:
        if hasattr(cls, attr):
            for child in getattr(cls, attr):
                child_cls = cls._child_classes[child]
                if attr == "argument_names":
                    argument_owner[child_cls.__name__] = cls
                _populate_rst_from_settings(rst_dir, child_cls, version, current_path)
    if hasattr(cls, "child_object_type"):
        child_cls = getattr(cls, "child_object_type")
        _populate_rst_from_settings(rst_dir, child_cls, version, current_path)


def _populate_rst_from_settings(rst_dir, cls, version, path=""):
    """Write the rst page for ``cls``, then write pages for its children.

    A class is written at most once, tracked by ``rst_list``. ``path`` is the
    dotted path to ``cls``'s parent and is used for the deprecation table.
    """
    current_path = f"{path}.{cls._python_name}" if path else cls._python_name
    cls_name = cls.__name__
    cls_orig_name = cls._python_name
    rstpath = os.path.normpath(os.path.join(rst_dir, cls_name + ".rst"))
    with open(rstpath, "w", encoding="utf-8") as r:
        _write_rst_header(
            r,
            cls,
            cls_name,
            cls_orig_name,
            version,
            current_path,
        )
        if cls is tree_root:
            _write_collapsible_tree(r, cls, show_summary=cls_name == "root")
        _write_rst_body(r, cls, cls_name)
    if rstpath not in rst_list:
        rst_list.append(rstpath)
        _recurse_rst_children(rst_dir, cls, version, current_path)


def _write_deprecated_rst_table(rst_dir, deprecated_class_version):
    """Write ``deprecated_apis.rst`` listing deprecated settings and their versions.

    The file is written into the doc source root, three levels above ``rst_dir``.
    """
    deprecated_rst = (Path(rst_dir).parents[3] / "deprecated_apis.rst").resolve()
    if deprecated_rst.exists():
        deprecated_rst.unlink()
    else:
        deprecated_rst.touch()

    deprecated_data = []
    fluent_header = ["Target", "Deprecated"]
    pyflunet_header = ["Target", "Deprecated", "Alternatives"]
    name = "Deprecated APIs"
    pyfluent_name = "Deprecated PyFluent APIs"
    fluent_name = "Deprecated Ansys Fluent APIs"

    for class_path, deprecated_name_and_version in deprecated_class_version.items():
        cls_name, deprecated_version = deprecated_name_and_version
        # Zero-width spaces let the long dotted path wrap inside the table cell
        # instead of forcing a page-wide horizontal scrollbar; the reference
        # target (<cls_name>) is left untouched so the link still resolves.
        display_path = class_path.replace("root.", "solver_session.settings.").replace(
            ".", ".\u200b"
        )
        settings_with_ref = f":ref:`{display_path} <{cls_name}>`"
        deprecated_data.append((settings_with_ref, deprecated_version))

    with open(deprecated_rst, "w", encoding="utf-8") as f:
        f.write(":orphan:\n\n")
        f.write(f"{name}\n")
        f.write(f'{"="*(len(name))}\n\n')
        f.write(
            "This page lists PyFluent and Ansys Fluent settings APIs that "
            "are deprecated, along with the release each was deprecated "
            "in. For deprecated PyFluent APIs, an alternative API to use "
            "instead is provided.\n\n"
        )

        f.write(f"{pyfluent_name}\n")
        f.write(f'{"-"*(len(pyfluent_name))}\n\n')
        f.write(".. list-table::\n")
        f.write("   :header-rows: 1\n")
        f.write("   :widths: 45 15 40\n\n")
        f.write("   * - " + "\n     - ".join(pyflunet_header) + "\n")
        for row in PYFLUENT_DEPRECATED_DATA:
            f.write("   * - " + "\n     - ".join(row) + "\n")
        f.write("\n")

        f.write(f"{fluent_name}\n")
        f.write(f'{"-"*(len(fluent_name))}\n\n')
        f.write(".. list-table::\n")
        f.write("   :header-rows: 1\n")
        f.write("   :widths: 75 25\n\n")
        f.write("   * - " + "\n     - ".join(fluent_header) + "\n")
        sorted_data = sorted(deprecated_data, key=lambda x: len(x[0]))
        for row in sorted_data:
            f.write("   * - " + "\n     - ".join(row) + "\n")


def _resolve_settings_class(root, path):
    """Return the settings class at a dotted path such as ``setup.models``."""
    cls = root
    for name in path.split("."):
        cls = cls._child_classes[name]
    return cls


if __name__ == "__main__":
    # Optional start path, e.g. ``python settings_rstgen.py setup.models``,
    # to generate pages only for that subtree (the start class becomes the top page).
    start_path = sys.argv[1] if len(sys.argv) > 1 else None
    print("Generating rst files for settings API classes")
    dirname = os.path.dirname(__file__)
    rst_dir = os.path.normpath(
        os.path.join(
            dirname,
            "source",
            "api",
            "solver",
            "_autosummary",
            "settings",
        )
    )

    if not os.path.exists(rst_dir):
        os.makedirs(rst_dir)

    image_tag = config.fluent_image_tag
    version = get_version_for_file_name(image_tag.lstrip("v"))
    print("Selecting Fluent version:", version)
    print("Set the environment variable FLUENT_IMAGE_TAG to change the version.")
    settings = importlib.import_module(
        f"ansys.fluent.core.generated.v{version}.solver.settings"
    )
    if start_path is None:
        start_cls = settings.root
        parent_path = ""
    else:
        start_cls = _resolve_settings_class(settings.root, start_path)
        parent_path = "root." + ".".join(start_path.split(".")[:-1])
        parent_path = parent_path.rstrip(".")
    _collect_paths(settings.root, ["root"], [settings.root])
    _collect_subtree(start_cls)
    tree_root = start_cls
    _populate_rst_from_settings(rst_dir, start_cls, version, parent_path)
    _write_deprecated_rst_table(rst_dir, deprecated_class_version)
