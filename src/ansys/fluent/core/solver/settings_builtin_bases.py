# Copyright (C) 2021 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: MIT
#
#
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Base classes for builtin setting classes."""

from typing import Any, ClassVar, Protocol, TypeGuard, runtime_checkable

from ansys.fluent.core.execution import _get_active_session
from ansys.fluent.core.solver.flobject import (
    DictStateType,
    InactiveObjectError,
    NamedObject,
    SettingsBase,
)
from ansys.fluent.core.solver.settings_builtin_data import DATA
from ansys.fluent.core.utils.fluent_version import FluentVersion


@runtime_checkable
class Solver(Protocol):
    """Solver session class for type hinting."""

    @property
    def settings(self) -> SettingsBase[DictStateType]:
        """Root settings object."""
        ...


# Hint of ``_get_settings_obj``'s ``builtin_settings_obj`` parameter. A runtime
# checker validates a Protocol hint with ``isinstance()``, which Python only
# allows on ``@runtime_checkable`` protocols.
@runtime_checkable
class _BuiltinSettingsObj(Protocol):
    """Structural type for generated builtin-setting instances."""

    _db_name: ClassVar[str]


def _get_settings_root(
    settings_source: SettingsBase[Any] | Solver,
) -> SettingsBase[Any]:
    def is_root_obj(obj: SettingsBase[Any] | Solver) -> TypeGuard[SettingsBase[Any]]:
        return isinstance(obj, SettingsBase) and obj.parent is None

    if is_root_obj(settings_source):
        return settings_source
    elif isinstance(settings_source, Solver) and is_root_obj(settings_source.settings):
        return settings_source.settings
    else:
        raise TypeError(
            f"{settings_source} is not a Settings root or a Solver session object."
        )


def _get_settings_obj(
    settings_root: SettingsBase[Any], builtin_settings_obj: _BuiltinSettingsObj
) -> Any:
    builtin_cls_db_name = builtin_settings_obj.__class__._db_name
    # Traverses from a typed root into dynamically-generated child objects.
    obj: Any = settings_root
    path = DATA[builtin_cls_db_name][1]
    found_path = None
    if isinstance(path, dict):
        version = FluentVersion(obj._version)
        for version_set, p in path.items():
            if version in version_set:
                found_path = p
                break
        if found_path is None:
            raise RuntimeError(f"{builtin_cls_db_name} is not supported in {version}.")
    elif isinstance(path, str):
        found_path = path
    comps = found_path.split(".")
    for i, comp in enumerate(comps):
        try:
            obj = getattr(obj, comp)
        except InactiveObjectError:
            raise InactiveObjectError(builtin_cls_db_name) from None
        if i < len(comps) - 1 and isinstance(obj, NamedObject):
            obj_name = getattr(builtin_settings_obj, comp)
            obj = obj[obj_name]
    return obj


def _initialize_settings(
    instance: Any,
    defaults: dict[str, Any],
    settings_source: SettingsBase[Any] | Solver | None = None,
    **kwargs: Any,
) -> None:
    active_session = _get_active_session()
    instance.__dict__.update(defaults | kwargs)
    if settings_source is not None:
        instance.settings_source = settings_source
    elif active_session:
        instance.settings_source = active_session


class _SingletonSetting:
    # Covers groups, named-object containers and commands.
    _db_name: ClassVar[str]

    def __init__(
        self, settings_source: SettingsBase[Any] | Solver | None = None, **kwargs: Any
    ) -> None:
        _initialize_settings(self, {"settings_source": None}, settings_source, **kwargs)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "settings_source":
            settings_root = _get_settings_root(value)
            obj = _get_settings_obj(settings_root, self)
            self.__class__ = obj.__class__
            self.__dict__.clear()
            self.__dict__.update(obj.__dict__ | dict(settings_source=settings_root))
        else:
            super().__setattr__(name, value)


class _NonCreatableNamedObjectSetting:
    _db_name: ClassVar[str]

    def __init__(
        self,
        name: str,
        settings_source: SettingsBase[Any] | Solver | None = None,
        **kwargs: Any,
    ) -> None:
        self.name: str = name
        _initialize_settings(
            self, {"settings_source": None, "name": name}, settings_source, **kwargs
        )

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "settings_source":
            settings_root = _get_settings_root(value)
            obj = _get_settings_obj(settings_root, self)
            obj = obj[self.name]
            self.__class__ = obj.__class__
            self.__dict__.clear()
            self.__dict__.update(obj.__dict__ | dict(settings_source=settings_root))
        else:
            super().__setattr__(name, value)


class _CreatableNamedObjectSetting:
    _db_name: ClassVar[str]

    def __init__(
        self,
        settings_source: SettingsBase[Any] | Solver | None = None,
        name: str | None = None,
        new_instance_name: str | None = None,
        **kwargs: Any,
    ) -> None:
        if name and new_instance_name:
            raise ValueError("Cannot specify both name and new_instance_name.")
        self.name: str | None = name
        self.new_instance_name: str | None = new_instance_name
        _initialize_settings(
            self,
            {
                "settings_source": None,
                "name": name,
                "new_instance_name": new_instance_name,
            },
            settings_source,
            **kwargs,
        )

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "settings_source":
            settings_root = _get_settings_root(value)
            obj = _get_settings_obj(settings_root, self)
            if self.name:
                obj = obj[self.name]
            elif self.new_instance_name:
                obj = obj.create(self.new_instance_name)
            else:
                obj = obj.create()
            self.__class__ = obj.__class__
            self.__dict__.clear()
            self.__dict__.update(obj.__dict__ | dict(settings_source=settings_root))
        else:
            super().__setattr__(name, value)


_CommandSetting = _SingletonSetting
