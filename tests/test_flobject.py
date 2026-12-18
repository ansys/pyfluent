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

"""Unit tests for flobject module."""

from collections.abc import MutableMapping
import inspect
import io
import warnings
import weakref

import pytest
from test_utils import MockTracingInterceptor, count_key_recursive

from ansys.fluent.core import ExposureLevel
from ansys.fluent.core.codegen import settingsgen
from ansys.fluent.core.diagnostics.exceptions import (
    DeprecatedSettingWarning,
    PyFluentDeprecationWarning,
    PyFluentUserWarning,
)
from ansys.fluent.core.examples import download_file
from ansys.fluent.core.services.interceptors import TracingInterceptor
from ansys.fluent.core.services.settings import BaseSettings
from ansys.fluent.core.solver import flobject
from ansys.fluent.core.solver.flobject import (
    InactiveObjectError,
    _gethash,
    find_children,
)
from ansys.fluent.core.utils.fluent_version import FluentVersion
import ansys.units


@pytest.mark.parametrize(
    "journal, expected",
    [
        (
            "solver.settings.velocity = 0.4",
            "solver.settings.velocity.set_state(0.4)",
        ),
        (
            "solver.settings.inlet['a = b'].value = {'name': 'c = d'}",
            "solver.settings.inlet['a = b'].value.set_state({'name': 'c = d'})",
        ),
        (
            'A.B["name"].C = 0.6',
            "A.B['name'].C.set_state(0.6)",
        ),
        (
            "solver.settings.materials.fluid['new'] = {}",
            "solver.settings.materials.fluid['new'] = {}",
        ),
        (
            "solver.settings.value = 1, 2",
            "solver.settings.value.set_state((1, 2))",
        ),
        (
            "solver.settings.value = (1, 2)",
            "solver.settings.value.set_state((1, 2))",
        ),
        (
            "solver.settings.value = (((1, 2)))",
            "solver.settings.value.set_state((1, 2))",
        ),
        (
            "solver.settings.value = ((1), (2))",
            "solver.settings.value.set_state((1, 2))",
        ),
        ("solver.settings.value = ()", "solver.settings.value.set_state(())"),
        ("solver.settings.value = 1,", "solver.settings.value.set_state((1,))"),
        (
            "solver.settings.value = (0.4, 'm/s')",
            "solver.settings.value.set_state((0.4, 'm/s'))",
        ),
        (
            "solver.settings.value = 1 # note",
            "solver.settings.value.set_state(1)",
        ),
        (
            "solver.settings.value = (1, 2) # note",
            "solver.settings.value.set_state((1, 2))",
        ),
        (
            "solver.settings.value.set_state(0.4)",
            "solver.settings.value.set_state(0.4)",
        ),
        ("solver.settings.value = ", "solver.settings.value ="),
    ],
)
def test_alias_setting_warning_uses_set_state(monkeypatch, journal, expected):
    monkeypatch.setattr(
        flobject._Alias,
        "scheme_eval",
        lambda expression: journal if "close-output-port" in expression else None,
    )
    monkeypatch.setattr(flobject._Alias, "once", True)

    with pytest.warns(DeprecatedSettingWarning) as recorded:
        with flobject._Alias()._while_setting_state():
            pass

    assert str(recorded[0].message) == (
        "This setting has been renamed or moved. Use the current path:\n" + expected
    )


@pytest.mark.parametrize(
    "operation, journal",
    [
        ("_while_executing_command", "solver.settings.copy(from_ = 'a', to = 'b')"),
        ("_while_creating", "solver.settings.materials.fluid['new'] = {}"),
    ],
)
def test_alias_non_setting_warning_is_unchanged(monkeypatch, operation, journal):
    monkeypatch.setattr(
        flobject._Alias,
        "scheme_eval",
        lambda expression: journal if "close-output-port" in expression else None,
    )
    monkeypatch.setattr(flobject._Alias, "once", True)

    with pytest.warns(DeprecatedSettingWarning) as recorded:
        with getattr(flobject._Alias(), operation)():
            pass

    assert str(recorded[0].message) == (
        "A newer syntax is available to perform the last operation:\n" + journal
    )


class Setting:
    """Base class for setting objects."""

    def __init__(self, parent):
        self.parent = None if parent is None else weakref.proxy(parent)

    def get_attr(self, attr):
        attrs = self.get_attrs([attr])
        if attrs.get("active?"):
            return attrs[attr]
        else:
            raise RuntimeError("Object is not active")

    def get_attrs(self, attrs):
        active = self.attrs.get("active?", lambda self: True)(self)
        if active:
            return {attr: self.attrs[attr](self) for attr in attrs}
        else:
            return {"active?": False}

    attrs = {
        "active?": lambda self: True,
        "deprecated-version": lambda self: None,
    }


class PrimitiveSetting(Setting):
    """Primitive setting objects."""

    value = None

    def get_state(self):
        return self.value

    def set_state(self, value):
        self.value = value

    @classmethod
    def get_static_info(cls):
        ret = {"type": cls.objtype}
        if cls.__doc__:
            ret["help"] = cls.__doc__
        return ret


class Bool(PrimitiveSetting):
    objtype = "boolean"


class Int(PrimitiveSetting):
    objtype = "integer"


class Real(PrimitiveSetting):
    objtype = "real"


class String(PrimitiveSetting):
    objtype = "string/symbol"


class BoolList(PrimitiveSetting):
    objtype = "boolean-list"


class IntList(PrimitiveSetting):
    objtype = "integer-list"


class RealList(PrimitiveSetting):
    objtype = "real-list"


class StringList(PrimitiveSetting):
    objtype = "string-list"


class Group(Setting):
    """Group objects."""

    objtype = "group"
    children = {}
    commands = {}

    def __init__(self, parent):
        super().__init__(parent)
        self.objs = {c: v(self) for c, v in self.children.items()}

    def get_state(self):
        ret = {}
        for c in self.children:
            cobj = self.objs[c]
            if cobj.get_attr("active?"):
                ret[c] = cobj.get_state()
        return ret

    def set_state(self, value):
        for c in self.children:
            v = value.get(c)
            if v is not None:
                self.objs[c].set_state(v)

    def get_child(self, c):
        return self.objs[c]

    def get_command(self, c):
        return self.commands[c](self)

    @classmethod
    def get_static_info(cls):
        ret = {"type": cls.objtype}
        if cls.__doc__:
            ret["help"] = cls.__doc__
        if cls.children:
            ret["children"] = {c: v.get_static_info() for c, v in cls.children.items()}
        if cls.commands:
            ret["commands"] = {c: v.get_static_info() for c, v in cls.commands.items()}
        return ret


class NamedObject(Setting, MutableMapping):
    """NamedObject class."""

    objtype = "named-object"
    commands = {}
    # To be overridden by child classes
    # child_object_type = None

    def __init__(self, parent):
        super().__init__(parent)
        self._objs = {}

    def __getitem__(self, name):
        return self._objs[name].get_state()

    def __setitem__(self, name, value):
        if name not in self._objs:
            self._objs[name] = self.child_object_type(self)
        return self._objs[name].set_state(value)

    def __delitem__(self, name):
        del self._objs[name]

    def __iter__(self):
        return iter(self._objs)

    def __len__(self):
        return len(self._objs)

    def get_child(self, c):
        return self._objs[c]

    def rename(self, new, old):
        self._objs = {(new if k == old else k): v for k, v in self._objs.items()}

    def get_object_names(self):
        return list(self._objs.keys())

    def get_command(self, c):
        return self.commands[c](self)

    def get_state(self):
        return {c: v.get_state() for c, v in self._objs.items()}

    def set_state(self, state):
        for k, v in state.items():
            self[k] = v

    @classmethod
    def get_static_info(cls):
        ret = {"type": cls.objtype}
        if cls.__doc__:
            ret["help"] = cls.__doc__
        ret["object_type"] = cls.child_object_type.get_static_info()
        if cls.commands:
            ret["commands"] = {c: v.get_static_info() for c, v in cls.commands.items()}
        try:
            if cls.user_creatable:
                ret["user_creatable"] = cls.user_creatable
        except AttributeError:
            ret["user_creatable"] = True
        return ret


class ListObject(Setting):
    """ListObject class."""

    objtype = "list-object"
    commands = {}
    # To be overridden by child classes
    # child_object_type = None

    def __init__(self, parent):
        super().__init__(parent)
        self._objs = []

    def __getitem__(self, index):
        return self._objs[index].get_state()

    def __setitem__(self, index, value):
        return self._objs[index].set_state(value)

    def __iter__(self):
        return iter(self._objs)

    def __len__(self):
        return len(self._objs)

    def size(self):
        return len(self._objs)

    def resize(self, new_size):
        if new_size > len(self._objs):
            for _ in range(len(self._objs), new_size):
                self._objs.append(self.child_object_type(self))
        elif new_size < len(self._objs):
            self._objs = self._objs[:new_size]

    def get_child(self, c):
        return self._objs[int(c)]

    def get_command(self, c):
        return self.commands[c](self)

    def get_state(self):
        return [x.get_state() for x in self._objs]

    def set_state(self, value):
        self.resize(len(value))
        for i, v in enumerate(value):
            self[i] = v

    @classmethod
    def get_static_info(cls):
        ret = {"type": cls.objtype}
        if cls.__doc__:
            ret["help"] = cls.__doc__
        ret["object_type"] = cls.child_object_type.get_static_info()
        if cls.commands:
            ret["commands"] = {c: v.get_static_info() for c, v in cls.commands.items()}
        return ret


class Command(Setting):
    """Command class."""

    objtype = "command"
    # To be overridden by child classes
    # arguments = None
    # cb = None

    def __init__(self, parent):
        self.attrs = super().attrs.copy()
        self.attrs["arguments-aliases"] = lambda self: {}
        self.attrs["read-only?"] = lambda self: False
        super().__init__(parent)

    def __call__(self, **kwds):
        args = []
        for k, v in self.arguments.items():
            a = kwds.get(k, v(self).get_state())
            args.append(a)
        return self.cb(*args)

    @classmethod
    def get_static_info(cls):
        ret = {"type": cls.objtype}
        if cls.__doc__:
            ret["help"] = cls.__doc__
        if cls.arguments:
            ret["arguments"] = {
                c: v.get_static_info() for c, v in cls.arguments.items()
            }
        return ret


class Root(Group):
    """Root class."""

    class G1(Group):
        class S1(String):
            attrs = {
                "active?": lambda self: not self.parent.objs["b-3"].get_state(),
                "allowed-values": lambda self: ["foo", "bar"],
                "deprecated-version": lambda self: None,
            }

        children = {
            "r-1": Real,
            "i-2": Int,
            "b-3": Bool,
            "s-4": S1,
        }

    class N1(NamedObject):
        class NC(Group):
            children = {
                "rl-1": RealList,
                "sl-1": StringList,
            }

        child_object_type = NC

    class L1(ListObject):
        class LC(Group):
            children = {
                "il-1": IntList,
                "bl-1": BoolList,
            }

        child_object_type = LC

    class Command1(Command):
        """Command1 class."""

        class A1(Real):
            value = 2.3

        class A2(Bool):
            value = True

        arguments = {
            "a-1": A1,
            "a-2": A2,
        }

        def cb(self, a1, a2):
            if a2 is True:
                self.parent.objs["g-1"].objs["r-1"].value += a1
            else:
                self.parent.objs["g-1"].objs["r-1"].value -= a1

    class CommandWithReturnType(Command):
        """Command with return type."""

        arguments = {}

        def cb(self):
            return ["A", "B", "C"]

    class CommandWithWrongReturnType(Command):
        """Command with wrong return type."""

        arguments = {}

        def cb(self):
            return [1, 2, 3]

    children = {
        "g-1": G1,
        "n-1": N1,
        "l-1": L1,
    }

    commands = {
        "c-1": Command1,
        "c-2": CommandWithReturnType,
        "c-3": CommandWithWrongReturnType,
    }


class Proxy:
    """Proxy class."""

    root = Root

    def __init__(self):
        self.r = self.root(None)

    def get_obj(self, path):
        if not path:
            return self.r
        obj = self.r
        for c in path.split("/"):
            try:
                obj = obj.get_child(c)
            except KeyError:
                obj = obj.get_command(c)
        return obj

    def get_var(self, path):
        return self.get_obj(path).get_state()

    def set_var(self, path, value):
        return self.get_obj(path).set_state(value)

    def rename(self, path, new, old):
        return self.get_obj(path).rename(new, old)

    def create(self, path, name):
        self.get_obj(path)[name] = {}

    def delete(self, path, name):
        del self.get_obj(path)[name]

    def resize_list_object(self, path, size):
        return self.get_obj(path).resize(size)

    def get_list_size(self, path):
        return self.get_obj(path).size()

    def get_object_names(self, path):
        return self.get_obj(path).get_object_names()

    def execute_cmd(self, path, command, **kwds):
        return self.get_obj(path).get_command(command)(**kwds)

    def get_attrs(self, path, attrs, recursive=False):
        return self.get_obj(path).get_attrs(attrs)

    @classmethod
    def get_static_info(cls):
        return cls.root.get_static_info()

    def is_interactive_mode(self):
        return False

    def has_wildcard(self, name: str) -> bool:
        return False


def test_primitives():
    r = flobject.get_root(Proxy())
    r.g_1.r_1.set_state(3.2)
    assert r.g_1.r_1() == 3.2
    r.g_1.i_2.set_state(-3)
    assert r.g_1.i_2() == -3
    r.g_1.b_3.set_state(True)
    assert r.g_1.b_3() is True
    r.g_1.b_3.set_state(False)
    assert r.g_1.b_3() is False
    r.g_1.s_4.set_state("foo")
    assert r.g_1.s_4() == "foo"


def test_state_assignment_deprecation():
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", PyFluentDeprecationWarning)
        r = flobject.get_root(Proxy())
        r.g_1.r_1.set_state(1.0)
        r.n_1["n1"] = {}
        assert not captured

        line = inspect.currentframe().f_lineno + 1
        r.g_1.r_1 = 3.2
        assert len(captured) == 1
        assert captured[0].category is PyFluentDeprecationWarning
        assert "r_1.set_state(value)" in str(captured[0].message)
        assert captured[0].filename == __file__
        assert captured[0].lineno == line
        assert r.g_1.r_1.get_state() == 3.2

        r.g_1 = {"i_2": 4}
        assert len(captured) == 2
        assert r.g_1.i_2.get_state() == 4


def test_command_argument_assignment_deprecation(mocker):
    r = flobject.get_root(Proxy())
    arg = r.c_1.a_1
    set_state = mocker.patch.object(type(arg), "set_state", autospec=True)
    with pytest.warns(PyFluentDeprecationWarning, match="a_1.set_state"):
        r.c_1.a_1 = 2.0
    set_state.assert_called_once_with(arg, 2.0)


def test_group():
    r = flobject.get_root(Proxy())
    r.g_1.set_state({"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "foo"})
    assert r.g_1() == {"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "foo"}
    r.g_1.set_state({"s_4": "bar"})
    assert r.g_1() == {"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "bar"}
    r.g_1.i_2.set_state(4)
    assert r.g_1() == {"r_1": 3.2, "i_2": 4, "b_3": False, "s_4": "bar"}


def test_settings_input_set_state():
    r = flobject.get_root(Proxy())
    r.g_1.set_state({"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "foo"})
    r.g_1.set_state(r_1=3.2, i_2=-3, b_3=False, s_4="foo")
    assert r.g_1() == {"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "foo"}
    r.g_1.set_state(s_4="bar")
    assert r.g_1() == {"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "bar"}
    r.g_1.set_state(i_2=4)
    assert r.g_1() == {"r_1": 3.2, "i_2": 4, "b_3": False, "s_4": "bar"}


def test_settings_input():
    r = flobject.get_root(Proxy())
    r.g_1.set_state({"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "foo"})
    r.g_1(r_1=3.2, i_2=-3, b_3=False, s_4="foo")
    assert r.g_1() == {"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "foo"}
    r.g_1(s_4="bar")
    assert r.g_1() == {"r_1": 3.2, "i_2": -3, "b_3": False, "s_4": "bar"}
    r.g_1(i_2=4)
    assert r.g_1() == {"r_1": 3.2, "i_2": 4, "b_3": False, "s_4": "bar"}


def test_named_object():
    r = flobject.get_root(Proxy())
    assert r.n_1.get_object_names() == []
    r.n_1["n1"] = {}
    r.n_1["n2"] = {}
    assert r.n_1.get_object_names() == ["n1", "n2"]
    r.n_1.create("n4")
    assert r.n_1.get_object_names() == ["n1", "n2", "n4"]
    del r.n_1["n1"]
    assert r.n_1.get_object_names() == ["n2", "n4"]
    r.n_1["n1"] = {"rl_1": [1.2, 3.4], "sl_1": ["foo", "bar"]}
    assert r.n_1["n1"]() == {"rl_1": [1.2, 3.4], "sl_1": ["foo", "bar"]}
    r.n_1.set_state({"n5": {"rl_1": [4.3, 2.1], "sl_1": ["oof", "rab"]}})
    assert r.n_1.get_object_names() == ["n2", "n4", "n1", "n5"]
    assert r.n_1["n5"]() == {"rl_1": [4.3, 2.1], "sl_1": ["oof", "rab"]}


def test_list_object():
    r = flobject.get_root(Proxy())
    assert r.l_1.get_size() == 0
    r.l_1.set_state(
        [
            {"il_1": None, "bl_1": None},
            {"il_1": None, "bl_1": None},
        ]
    )
    r.l_1[1].il_1.set_state([1, 2])
    assert r.l_1() == [
        {"il_1": None, "bl_1": None},
        {"il_1": [1, 2], "bl_1": None},
    ]

    assert r.l_1[0:1][0].il_1() is None
    assert r.l_1[1:2][0].il_1() == [1, 2]

    r.l_1.set_state([{"il_1": [3], "bl_1": [True, False]}])
    assert r.l_1() == [{"il_1": [3], "bl_1": [True, False]}]

    r.l_1.set_state(
        [
            {"il_1": [1], "bl_1": None},
            {"il_1": None, "bl_1": None},
            {"il_1": [2], "bl_1": None},
            {"il_1": None, "bl_1": None},
            {"il_1": [3], "bl_1": None},
        ]
    )
    assert [inner.il_1() for inner in r.l_1[::2]] == [[1], [2], [3]]


def test_list_object_set_state_with_quantity_values():
    class RealWithUnits(Real):
        attrs = Setting.attrs | {
            "units-quantity": lambda self: "length",
        }

    class RootWithQuantityList(Group):
        class L1(ListObject):
            child_object_type = RealWithUnits

        children = {
            "l-1": L1,
        }

    class ProxyWithQuantityList(Proxy):
        root = RootWithQuantityList

    r = flobject.get_root(ProxyWithQuantityList())
    inches = ansys.units.Quantity([1, 2, 34], "inch")
    inches_tuple = ([1, 2, 34], "inch")

    r.l_1.set_state(inches)

    # Expect conversion to SI units for Quantity input.
    assert r.l_1() == pytest.approx([0.0254, 0.0508, 0.8636])

    r.l_1.set_state(inches_tuple)

    # Expect equivalent conversion for tuple(sequence, units) input.
    assert r.l_1() == pytest.approx([0.0254, 0.0508, 0.8636])


def test_command():
    r = flobject.get_root(Proxy())
    r.g_1.r_1.set_state(2.4)
    r.c_1._setattr("_version", FluentVersion.v261)
    r.c_1()
    assert r.g_1.r_1() == 2.4 + 2.3
    r.c_1(a_2=False)
    assert r.g_1.r_1() == 2.4 + 2.3 - 2.3
    r.c_1(a_1=3.2, a_2=True)
    assert r.g_1.r_1() == 2.4 + 2.3 - 2.3 + 3.2
    r.c_1(a_1=4.5, a_2=False)
    assert r.g_1.r_1() == 2.4 + 2.3 - 2.3 + 3.2 - 4.5
    r.c_2._setattr("_version", FluentVersion.v271)
    r.c_3._setattr("_version", FluentVersion.v271)
    r.c_2._setattr("return_type", "string-list")
    r.c_3._setattr("return_type", "string-list")
    ret = r.c_2()
    assert ret == ["A", "B", "C"]
    with pytest.raises(TypeError):
        ret = r.c_3()


def test_attrs():
    r = flobject.get_root(Proxy())
    r._setattr("_version", "251")
    assert r.g_1.s_4.get_attr("active?")
    assert r.g_1.s_4.get_attr("allowed-values") == ["foo", "bar"]
    r.g_1.b_3.set_state(True)
    assert not r.g_1.s_4.get_attr("active?")
    with pytest.raises(InactiveObjectError):
        r.g_1.s_4.get_attr("allowed-values")


@pytest.mark.parametrize("version", ["251", "271", "272"])
def test_inactive_group_traversal_and_operations(version, monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = mocker.Mock(spec=BaseSettings)
    proxy.get_static_info.return_value = {
        "type": "group",
        "children": {
            "outer": {
                "type": "group",
                "children": {
                    "inner": {
                        "type": "group",
                        "children": {
                            "value": {"type": "integer", "has_allowed_values": True},
                            "option": {
                                "type": "string",
                                "has_allowed_values": True,
                                "allowed_values": ["static-a", "static-b"],
                            },
                            "beta": {
                                "type": "integer",
                                "api_exposure_level": "beta",
                            },
                        },
                    }
                },
                "child_aliases": {"old-value": "inner/value"},
                "commands": {
                    "run": {
                        "type": "command",
                        "arguments": {"input": {"type": "integer"}},
                    }
                },
                "queries": {"inspect": {"type": "query"}},
            }
        },
    }
    active = False

    def get_attrs(path, attrs, recursive=False):
        return {
            attr: (
                active or path != "outer"
                if attr == "active?"
                else ["server-value"] if attr == "allowed-values" else False
            )
            for attr in attrs
        }

    proxy.get_attrs.side_effect = get_attrs
    proxy.get_var.return_value = 42
    proxy.is_interactive_mode.return_value = False
    root = flobject.get_root(proxy, version=version)
    proxy.reset_mock()

    outer = root.outer
    value = outer.inner.value
    option = outer.inner.option
    alias = outer.old_value
    command = outer.run
    argument = command.input
    query = outer.inspect
    with pytest.raises(AttributeError):
        _ = outer.inner.beta
    assert proxy.mock_calls == []
    assert alias.path == value.path
    assert argument.path == "outer/run/input"

    with pytest.raises(AttributeError):
        _ = outer.missing
    assert not outer.is_active()
    assert value.is_active()
    proxy.get_attrs.reset_mock()
    assert not value.is_effectively_active()
    assert [call.args[0] for call in proxy.get_attrs.call_args_list] == ["", "outer"]
    assert not command.is_effectively_active()
    assert not query.is_effectively_active()
    with pytest.raises(InactiveObjectError):
        value.get_attr("read-only?")
    with pytest.raises(InactiveObjectError):
        value.allowed_values()
    with pytest.raises(InactiveObjectError):
        value.get_attrs(["allowed-values"])
    proxy.get_attrs.reset_mock()
    for read in (
        option.allowed_values,
        lambda: option.get_attr("allowed-values"),
        lambda: option.get_attrs(["allowed-values"])["allowed-values"],
    ):
        with pytest.warns(PyFluentUserWarning, match="static.*reference"):
            assert read() == ["static-a", "static-b"]
    assert all(call.args[1] == ["active?"] for call in proxy.get_attrs.call_args_list)
    with pytest.warns(PyFluentUserWarning):
        returned = option.allowed_values()
    returned.append("mutated")
    with pytest.warns(PyFluentUserWarning):
        assert option.allowed_values() == ["static-a", "static-b"]
    with warnings.catch_warnings():
        warnings.simplefilter("error", PyFluentUserWarning)
        with pytest.raises(PyFluentUserWarning):
            option.allowed_values()
    with pytest.raises(InactiveObjectError):
        option.get_attrs(["active?", "allowed-values"])
    with pytest.raises(InactiveObjectError):
        option.get_attrs(["allowed-values"], recursive=True)
    with pytest.raises(InactiveObjectError):
        option.default_value()
    with pytest.raises(InactiveObjectError):
        value.get_state()
    with pytest.raises(InactiveObjectError):
        value.set_state(42)
    with pytest.warns(PyFluentDeprecationWarning), pytest.raises(InactiveObjectError):
        outer.inner.value = 42
    with pytest.raises(InactiveObjectError):
        alias.set_state(42)
    with pytest.raises(InactiveObjectError):
        command()
    with pytest.raises(InactiveObjectError):
        command.execute_command()
    with pytest.raises(InactiveObjectError):
        query()
    proxy.execute_cmd.assert_not_called()
    proxy.execute_query.assert_not_called()
    proxy.get_var.assert_not_called()
    proxy.set_var.assert_not_called()

    active = True
    assert outer.is_active()
    assert value.is_effectively_active()
    assert command.is_effectively_active()
    assert query.is_effectively_active()
    assert value.allowed_values() == ["server-value"]
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always", PyFluentUserWarning)
        assert option.allowed_values() == ["server-value"]
    assert not captured
    assert value.get_state() == 42
    value.set_state(42)
    command()
    query()
    proxy.execute_cmd.assert_called_once()
    proxy.execute_query.assert_called_once()

    def get_attrs_after_deactivation(path, attrs, recursive=False):
        if attrs == ["allowed-values"]:
            return {"attrs": {"active?": False}}
        return get_attrs(path, attrs, recursive)

    proxy.get_attrs.side_effect = get_attrs_after_deactivation
    with pytest.warns(PyFluentUserWarning, match="static.*reference"):
        assert option.allowed_values() == ["static-a", "static-b"]
    with pytest.raises(InactiveObjectError):
        value.allowed_values()


def test_inactive_named_object_descendant(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = Proxy()
    root = flobject.get_root(proxy, version="271")
    root.n_1["existing"] = {}
    get_attrs = mocker.spy(proxy, "get_attrs")
    get_names = mocker.spy(proxy, "get_object_names")

    item = root.n_1["existing"]
    get_names.assert_called_once()
    get_attrs.reset_mock()
    monkeypatch.setattr(
        proxy.r.objs["n-1"]._objs["existing"], "attrs", {"active?": lambda _: False}
    )
    child = item.rl_1
    get_attrs.assert_not_called()
    assert child.path == "n-1/existing/rl-1"
    assert child.is_active()
    assert not child.is_effectively_active()
    with pytest.raises(InactiveObjectError, match="existing"):
        child.get_state()
    with pytest.raises(KeyError):
        _ = root.n_1["missing"]
    with pytest.raises(AttributeError):
        _ = root.n_1.rl_1

    monkeypatch.setattr(proxy.r.objs["n-1"], "attrs", {"active?": lambda _: False})
    assert root.n_1["existing"].rl_1.path == child.path
    with pytest.raises(InactiveObjectError, match="n_1"):
        root.n_1["existing"].rl_1.get_state()


def test_inactive_ancestor_checked_before_descendant(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = Proxy()
    root = flobject.get_root(proxy, version="271")
    value = root.g_1.r_1
    monkeypatch.setattr(proxy.r.objs["g-1"], "attrs", {"active?": lambda _: False})
    original_get_attrs = proxy.get_attrs

    def get_attrs(path, attrs, recursive=False):
        if path == "g-1/r-1":
            raise RuntimeError("descendant is inaccessible")
        return original_get_attrs(path, attrs, recursive)

    get_attrs_mock = mocker.patch.object(proxy, "get_attrs", side_effect=get_attrs)
    with pytest.raises(InactiveObjectError, match="g_1"):
        value.set_state(42)
    assert [call.args[0] for call in get_attrs_mock.call_args_list] == ["", "g-1"]


def test_inactive_containers_do_not_modify_state(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = Proxy()
    root = flobject.get_root(proxy, version="271")
    root.n_1["existing"] = {}
    create = mocker.spy(proxy, "create")
    delete = mocker.spy(proxy, "delete")
    resize = mocker.spy(proxy, "resize_list_object")
    monkeypatch.setattr(proxy.r.objs["n-1"], "attrs", {"active?": lambda _: False})
    monkeypatch.setattr(proxy.r.objs["l-1"], "attrs", {"active?": lambda _: False})

    with pytest.raises(InactiveObjectError):
        root.n_1["new"] = {}
    with pytest.raises(InactiveObjectError):
        del root.n_1["existing"]
    with pytest.raises(InactiveObjectError):
        root.l_1.set_state(ansys.units.Quantity([1, 2], "m"))
    create.assert_not_called()
    delete.assert_not_called()
    resize.assert_not_called()


def test_wildcard_state_checks_concrete_ancestors(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = Proxy()
    root = flobject.get_root(proxy, version="271")
    mocker.patch.object(proxy, "has_wildcard", return_value=True)
    get_var = mocker.patch.object(proxy, "get_var", return_value={})

    child = root.n_1["*"].rl_1
    get_attrs = mocker.spy(proxy, "get_attrs")
    assert child.is_effectively_active()
    assert all("*" not in call.args[0] for call in get_attrs.call_args_list)
    assert child.get_state() == {}
    get_var.assert_called_once_with("n-1/*/rl-1")

    monkeypatch.setattr(proxy.r.objs["n-1"], "attrs", {"active?": lambda _: False})
    get_var.reset_mock()
    assert not child.is_effectively_active()
    with pytest.raises(InactiveObjectError):
        child.get_state()
    get_var.assert_not_called()


def test_effective_activity_propagates_server_errors(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = Proxy()
    root = flobject.get_root(proxy, version="271")
    mocker.patch.object(proxy, "get_attrs", side_effect=RuntimeError("server error"))

    with pytest.raises(RuntimeError, match="server error"):
        root.g_1.r_1.is_effectively_active()


def test_effective_activity_checks_entire_path(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    proxy = Proxy()
    root = flobject.get_root(proxy, version="271")
    child = root.g_1.r_1
    get_attrs = mocker.spy(proxy, "get_attrs")

    assert child.is_effectively_active()
    assert [call.args[0] for call in get_attrs.call_args_list] == [
        "",
        "g-1",
        "g-1/r-1",
    ]
    monkeypatch.setattr(
        proxy.r.objs["g-1"].objs["r-1"], "attrs", {"active?": lambda _: False}
    )
    assert not child.is_effectively_active()


def test_actions_check_inactive_ancestor_first(monkeypatch, mocker):
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)
    root_cls, _ = flobject.get_cls(
        "",
        {
            "type": "group",
            "children": {
                "outer": {
                    "type": "group",
                    "commands": {"run": {"type": "command"}},
                    "queries": {"inspect": {"type": "query"}},
                }
            },
        },
        version="271",
    )
    proxy = mocker.Mock(spec=BaseSettings)

    def get_attrs(path, attrs, recursive=False):
        if path.startswith("outer/"):
            raise RuntimeError("descendant is inaccessible")
        return {"active?": path != "outer"}

    proxy.get_attrs.side_effect = get_attrs
    root = root_cls()
    root.set_flproxy(proxy)
    create_cls, _ = flobject.get_cls("create", {"type": "command"}, version="271")
    positional_command = create_cls(parent=root.outer)
    for action in (root.outer.run, positional_command, root.outer.inspect):
        with pytest.raises(InactiveObjectError, match="outer"):
            action()


def test_get_cls_base_resolution_and_fallback(caplog):
    cls, _ = flobject.get_cls("create", {"type": "command"}, version="271")
    assert issubclass(cls, flobject.CommandWithPositionalArgs)

    dict_cls, _ = flobject.get_cls("state", {"type": "dict"}, version="271")
    assert issubclass(dict_cls, flobject.Dict)
    assert dict_cls._state_type == flobject.DictStateType

    command_cls, _ = flobject.get_cls(
        "restore-topology",
        {"type": "command", "arguments": {"state": {"type": "dict"}}},
        version="271",
    )
    assert "state" in command_cls.argument_names

    with caplog.at_level("WARNING", logger="pyfluent.settings_api"):
        fallback_cls, _ = flobject.get_cls(
            "unknown", {"type": "unknown-type"}, version="271"
        )
    assert issubclass(fallback_cls, flobject.String)
    assert "Falling back to String." in caplog.text


def test_get_cls_named_object_mixins_and_command_filtering():
    creatable_info = {
        "type": "named-object",
        "user_creatable": True,
        "object_type": {"type": "group"},
        "commands": {
            "create": {"type": "command"},
            "delete": {"type": "command"},
            "exit": {"type": "command"},
        },
    }

    cls_old, _ = flobject.get_cls("n-1", creatable_info, version="242")
    assert issubclass(cls_old, flobject.CreatableNamedObjectMixinOld)
    assert any(name.startswith("create") for name in cls_old.command_names)
    assert "exit" not in cls_old.command_names

    cls_new, _ = flobject.get_cls("n-1", creatable_info, version="251")
    assert issubclass(cls_new, flobject.CreatableNamedObjectMixin)
    assert "create" in cls_new.command_names
    assert "exit" not in cls_new.command_names

    non_creatable_info = {
        "type": "named-object",
        "user_creatable": False,
        "object_type": {"type": "group"},
        "commands": {
            "create": {"type": "command"},
            "delete": {"type": "command"},
            "exit": {"type": "command"},
        },
    }
    cls_non_creatable, _ = flobject.get_cls("n-1", non_creatable_info, version="271")
    assert issubclass(cls_non_creatable, flobject._NonCreatableNamedObjectMixin)
    assert "create" not in cls_non_creatable.command_names
    assert "delete" in cls_non_creatable.command_names
    assert "exit" not in cls_non_creatable.command_names


def test_get_cls_aliases_allowed_values_and_deprecation_metadata():
    info = {
        "type": "string",
        "has_allowed_values": True,
        "deprecated_version": "22.2",
        "has_migration_adapter": True,
        "child_aliases": {"legacy-name": "new-name"},
        "command_aliases": {"legacy-cmd": "../new-cmd"},
        "allowed_values": ["yes", "1st choice", ""],
    }
    cls, _ = flobject.get_cls("node", info, version="271")

    assert cls._deprecated_version == "22.2"
    assert cls._has_migration_adapter is True
    assert cls._static_allowed_values == ["yes", "1st choice", ""]

    assert "legacy_name" in cls._child_aliases
    assert cls._child_aliases["legacy_name"] == ("new_name", "legacy-name")
    assert "legacy_cmd" in cls._child_aliases
    assert cls._child_aliases["legacy_cmd"] == ("../new_cmd", "legacy-cmd")

    assert str(getattr(cls, "YES")) == "yes"
    assert str(getattr(cls, "CASE_1ST_CHOICE")) == "1st choice"
    assert str(getattr(cls, "EMPTY_STRING")) == ""

    cls_not_deprecated, _ = flobject.get_cls(
        "node", {"type": "real", "deprecated_version": "22.1"}, version="271"
    )
    assert cls_not_deprecated._deprecated_version == ""


def test_allowed_value_object_api():
    allowed_values = ["laminar", "k-omega"]
    current_state = ["laminar"]

    class ValueProxy:
        def get_attrs(self, path, attrs, recursive=False):
            return {
                attr: allowed_values if attr == "allowed-values" else True
                for attr in attrs
            }

        def get_var(self, path):
            return current_state[0]

        def set_var(self, path, value):
            current_state[0] = value

    setting_class, _ = flobject.get_cls(
        "model",
        {
            "type": "string",
            "has_allowed_values": True,
            "allowed_values": ["laminar", "k-omega"],
        },
        version="271",
    )
    setting = setting_class("model")
    setting.set_flproxy(ValueProxy())

    current_value = setting.get()
    assert current_value == setting.LAMINAR
    assert current_value.is_active()

    set_laminar = setting.set.laminar
    allowed_values[:] = ["k-omega"]
    with pytest.raises(ValueError):
        set_laminar()
    assert current_state[0] == "laminar"
    assert not setting.LAMINAR.is_active()
    assert "laminar" not in dir(setting.set)
    assert "k_omega" in dir(setting.set)
    assert "_setting" in dir(setting.set)

    setting.set.k_omega()
    assert current_state[0] == "k-omega"

    allowed_values[:] = ["server-only-value"]
    assert "server_only_value" not in dir(setting.set)
    with pytest.raises(AttributeError):
        setting.set.server_only_value
    current_state[0] = "server-only-value"
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert setting.get() == "server-only-value"


@pytest.mark.parametrize(
    ("obj_type", "has_allowed_values", "values", "expected"),
    [
        ("string", True, ["a"], True),
        ("string/symbol", True, ["a"], True),
        ("string-list", True, ["a"], False),
        ("integer", True, ["a"], False),
        ("string", True, [], False),
        ("string", False, ["a"], False),
    ],
)
def test_get_and_set_only_for_static_single_string_enums(
    obj_type, has_allowed_values, values, expected
):
    cls, _ = flobject.get_cls(
        "node",
        {
            "type": obj_type,
            "has_allowed_values": has_allowed_values,
            "allowed_values": values,
        },
        version="271",
    )
    assert hasattr(cls, "set") is expected
    assert hasattr(cls, "get") is expected


@pytest.mark.parametrize(
    "allowed_values",
    [["a-b", "a_b"], ["_setting", "_setting_"], ["Laminar", "laminar"]],
)
def test_colliding_set_method_names_raise_at_build_time(allowed_values):
    with pytest.raises(ValueError, match="both map to the setter name"):
        flobject.get_cls(
            "node",
            {
                "type": "string",
                "has_allowed_values": True,
                "allowed_values": allowed_values,
            },
            version="271",
        )


def test_setting_setter_exclusions(mocker):
    proxy = mocker.Mock()
    for setting_name, allowed_values, ambiguous_name, expected_methods in (
        ("pattern", ["----", "....", "-.-.", "solid"], "____", {"solid": "solid"}),
        ("bitrate-scale", ["k", "K", "other"], "k", {"other": "other"}),
    ):
        info = {
            "type": "string",
            "has_allowed_values": True,
            "allowed_values": allowed_values,
        }
        cls, _ = flobject.get_cls(setting_name, info, version="271")
        assert cls._static_allowed_values == allowed_values
        assert cls._set_methods == expected_methods
        assert all(
            flobject.to_constant_name(value) not in cls.__dict__
            for value in allowed_values
        )
        data = settingsgen._populate_data(cls, {}, "271")
        generated, stub = io.StringIO(), io.StringIO()
        settingsgen._write_optional_attrs(generated, stub, data)
        assert "_FlStringConstant" not in generated.getvalue()
        assert "Final[str]" not in stub.getvalue()
        assert repr(allowed_values) in generated.getvalue()

        proxy.get_attrs.side_effect = (
            lambda path, attrs, recursive=False, values=allowed_values: {
                attr: values if attr == "allowed-values" else True for attr in attrs
            }
        )
        setting = cls(setting_name)
        setting.set_flproxy(proxy)
        proxy.get_var.return_value = allowed_values[0]
        assert setting.get() == allowed_values[0]
        assert ambiguous_name not in dir(setting.set)
        with pytest.raises(AttributeError, match="has no method"):
            getattr(setting.set, ambiguous_name)
        for value in allowed_values:
            setting.set_state(value)
            proxy.set_var.assert_called_with(setting_name, value)
        with pytest.raises(ValueError, match="both map to the setter name"):
            flobject.get_cls("other_setting", info, version="271")

    normal, _ = flobject.get_cls(
        "other_setting",
        {"type": "string", "has_allowed_values": True, "allowed_values": ["solid"]},
        version="271",
    )
    assert str(normal.SOLID) == "solid"
    generated, stub = io.StringIO(), io.StringIO()
    settingsgen._write_optional_attrs(
        generated, stub, settingsgen._populate_data(normal, {}, "271")
    )
    assert "SOLID = _FlStringConstant('solid')" in generated.getvalue()
    assert "SOLID: Final[str] = 'solid'" in stub.getvalue()

    assert flobject._set_method_values(["----", "..", "----"], "pattern") == {
        "____": "----",
        "__": "..",
    }
    assert (
        flobject._set_method_values(["-.-.", "....", "----", "-.-."], "pattern") == {}
    )


def test_custom_allowed_value_names(mocker, monkeypatch):
    monkeypatch.setitem(
        flobject._CUSTOM_ALLOWED_VALUE_NAMES,
        "criteria",
        {">=": "GREATER_THAN_OR_EQUAL"},
    )
    allowed_values = [">=", "<=", "solid"]
    cls, _ = flobject.get_cls(
        "criteria",
        {
            "type": "string",
            "has_allowed_values": True,
            "allowed_values": allowed_values,
        },
        version="271",
    )
    proxy = mocker.Mock()
    proxy.get_var.return_value = ">="
    proxy.get_attrs.side_effect = lambda path, attrs, recursive=False: {
        attr: allowed_values if attr == "allowed-values" else True for attr in attrs
    }
    setting = cls("criteria")
    setting.set_flproxy(proxy)
    assert setting.GREATER_THAN_OR_EQUAL == ">="
    assert setting.get().is_active()
    assert str(cls.__) == "<="
    assert str(cls.SOLID) == "solid"
    assert "greater_than_or_equal" in dir(setting.set)
    assert "__" in dir(setting.set)
    assert "solid" in dir(setting.set)

    generated, stub = io.StringIO(), io.StringIO()
    settingsgen._write_optional_attrs(
        generated, stub, settingsgen._populate_data(cls, {}, "271")
    )
    assert "GREATER_THAN_OR_EQUAL = _FlStringConstant('>=')" in generated.getvalue()
    assert "GREATER_THAN_OR_EQUAL: Final[str] = '>='" in stub.getvalue()
    assert "def greater_than_or_equal(self) -> None" in stub.getvalue()
    assert "__ = _FlStringConstant('<=')" in generated.getvalue()
    assert "SOLID = _FlStringConstant('solid')" in generated.getvalue()
    assert "__: Final[str] = '<='" in stub.getvalue()
    assert "SOLID: Final[str] = 'solid'" in stub.getvalue()
    namespace = {"_FlStringConstant": flobject._FlStringConstant}
    exec("class Generated:\n" + generated.getvalue(), namespace)
    assert str(namespace["Generated"].GREATER_THAN_OR_EQUAL) == ">="

    normal, _ = flobject.get_cls(
        "other",
        {"type": "string", "has_allowed_values": True, "allowed_values": [">="]},
        version="271",
    )
    assert str(normal.__) == ">="
    assert normal._set_methods == {"__": ">="}


@pytest.fixture
def root_player_custom_names(monkeypatch):
    monkeypatch.setitem(
        flobject._CUSTOM_ALLOWED_VALUE_NAMES,
        "player",
        flobject._CUSTOM_ALLOWED_VALUE_NAMES["results.animations.playback.play.player"],
    )


def test_player_custom_constants_with_colliding_setters(
    mocker, root_player_custom_names
):
    values = ["<<", "<", "<|", "[]", "|>", ">", ">>"]
    assert "player" not in flobject._EXCLUDED_ALLOWED_VALUE_SETTINGS
    cls, _ = flobject.get_cls(
        "player",
        {"type": "string", "has_allowed_values": True, "allowed_values": values},
        version="271",
    )
    expected = {
        "REWIND": "<<",
        "STEP_BACK": "<",
        "PREVIOUS_TRACK": "<|",
        "STOP": "[]",
        "PLAY": "|>",
        "STEP_FORWARD": ">",
        "FAST_FORWARD": ">>",
    }
    assert cls._set_methods == {name.lower(): value for name, value in expected.items()}
    for name, value in expected.items():
        assert str(getattr(cls, name)) == value

    proxy = mocker.Mock()
    proxy.get_var.return_value = "<<"
    dynamic_values = values.copy()
    proxy.get_attrs.side_effect = lambda path, attrs, recursive=False: {
        attr: dynamic_values if attr == "allowed-values" else True for attr in attrs
    }
    setting = cls("player")
    setting.set_flproxy(proxy)
    assert setting.get().is_active()
    for name, value in expected.items():
        getattr(setting.set, name.lower())()
        proxy.set_var.assert_called_with("player", value)
    set_play = setting.set.play
    dynamic_values.remove("|>")
    assert "play" not in dir(setting.set)
    with pytest.raises(ValueError):
        set_play()

    generated, stub = io.StringIO(), io.StringIO()
    settingsgen._write_optional_attrs(
        generated, stub, settingsgen._populate_data(cls, {}, "271")
    )
    for name, value in expected.items():
        assert f"{name} = _FlStringConstant({value!r})" in generated.getvalue()
        assert f"{name}: Final[str] = {value!r}" in stub.getvalue()
        assert f"def {name.lower()}(self) -> None" in stub.getvalue()


def test_custom_names_are_scoped_to_setting(
    monkeypatch, mocker, root_player_custom_names
):
    monkeypatch.setitem(
        flobject._CUSTOM_ALLOWED_VALUE_NAMES, "marker-symbol", {"|>": "RIGHT_TRIANGLE"}
    )
    info = {"type": "string", "has_allowed_values": True, "allowed_values": ["|>"]}
    proxy = mocker.Mock()
    proxy.get_var.return_value = "|>"
    proxy.get_attrs.side_effect = lambda path, attrs, recursive=False: {
        attr: ["|>"] if attr == "allowed-values" else True for attr in attrs
    }

    for setting_name, constant in (
        ("player", "PLAY"),
        ("marker-symbol", "RIGHT_TRIANGLE"),
    ):
        cls, _ = flobject.get_cls(setting_name, info, version="271")
        setting = cls(setting_name)
        setting.set_flproxy(proxy)
        assert getattr(setting, constant) == "|>"
        assert setting.get().is_active()
        getattr(setting.set, constant.lower())()
        proxy.set_var.assert_called_with(setting_name, "|>")
        generated, stub = io.StringIO(), io.StringIO()
        settingsgen._write_optional_attrs(
            generated, stub, settingsgen._populate_data(cls, {}, "271")
        )
        assert f"{constant} = _FlStringConstant('|>')" in generated.getvalue()
        assert f"{constant}: Final[str] = '|>'" in stub.getvalue()
        assert f"def {constant.lower()}(self) -> None" in stub.getvalue()

    other, _ = flobject.get_cls("other", info, version="271")
    assert str(other.__) == "|>"
    assert other._set_methods == {"__": "|>"}


def test_custom_names_are_scoped_to_full_path(monkeypatch, mocker):
    monkeypatch.setitem(
        flobject._CUSTOM_ALLOWED_VALUE_NAMES, "other.play.player", {"|>": "ADVANCE"}
    )
    info = {"type": "string", "has_allowed_values": True, "allowed_values": ["|>"]}
    proxy = mocker.Mock()
    proxy.get_var.return_value = "|>"
    proxy.get_attrs.side_effect = lambda path, attrs, recursive=False: {
        attr: ["|>"] if attr == "allowed-values" else True for attr in attrs
    }

    for path, constant in (
        ("results.animations.playback.play.player", "PLAY"),
        ("other.play.player", "ADVANCE"),
        ("unmapped.play.player", "__"),
    ):
        parts = path.split(".")
        parent = None
        for name in parts[:-1]:
            parent = type(
                name,
                (),
                {
                    "fluent_name": name,
                    "_parent_class": parent,
                    "exposure_level": ExposureLevel.STABLE,
                },
            )
        cls, _ = flobject.get_cls(parts[-1], info, parent=parent, version="271")
        setting = cls("player")
        setting.set_flproxy(proxy)
        assert getattr(setting, constant) == "|>"
        assert setting.get().is_active()
        getattr(setting.set, constant.lower())()
        proxy.set_var.assert_called_with("player", "|>")
        generated, stub = io.StringIO(), io.StringIO()
        settingsgen._write_optional_attrs(
            generated, stub, settingsgen._populate_data(cls, {}, "271")
        )
        assert f"{constant} = _FlStringConstant('|>')" in generated.getvalue()
        assert f"def {constant.lower()}(self) -> None" in stub.getvalue()
        namespace = {
            "flobject": flobject,
            "_FlStringConstant": flobject._FlStringConstant,
        }
        exec(
            "class Generated(flobject.String, flobject._StaticStringAllowedValuesMixin):\n"
            "    fluent_name = 'player'\n"
            "    _version = '271'\n" + generated.getvalue(),
            namespace,
        )
        generated_setting = namespace["Generated"]("player")
        generated_setting.set_flproxy(proxy)
        assert generated_setting.get().is_active()


def test_get_supports_previously_generated_custom_constants(mocker):
    class GeneratedPlayer(flobject.String, flobject._StaticStringAllowedValuesMixin):
        fluent_name = "player"
        _version = "271"
        PLAY = flobject._FlStringConstant("|>")
        _set_methods = {"play": "|>"}

    proxy = mocker.Mock()
    proxy.get_var.return_value = "|>"
    proxy.get_attrs.side_effect = lambda path, attrs, recursive=False: {
        attr: ["|>"] if attr == "allowed-values" else True for attr in attrs
    }
    setting = GeneratedPlayer("player")
    setting.set_flproxy(proxy)
    assert setting.get().is_active()


@pytest.mark.parametrize(
    "prefix", ["parametric-studies", "parameter-workspace.parametric-studies"]
)
@pytest.mark.parametrize("node", ["add-constraint", "child-object-type"])
def test_criteria_custom_names_use_full_fluent_path(prefix, node):
    path = (
        f"{prefix}.child-object-type.optislang-capabilities.optimize.criteria"
        f".{node}.criteria"
    )
    parent = None
    for name in path.split(".")[:-1]:
        parent = type(
            name,
            (),
            {
                "fluent_name": name,
                "_parent_class": parent,
                "exposure_level": ExposureLevel.STABLE,
            },
        )
    cls, _ = flobject.get_cls(
        "criteria",
        {"type": "string", "has_allowed_values": True, "allowed_values": [">=", "<="]},
        parent=parent,
        version="271",
    )
    assert cls.GREATER_THAN_OR_EQUAL == ">="
    assert cls.LESS_THAN_OR_EQUAL == "<="
    assert cls._set_methods == {
        "greater_than_or_equal": ">=",
        "less_than_or_equal": "<=",
    }


def test_non_excluded_setting_uses_custom_and_automatic_names(root_player_custom_names):
    cls, _ = flobject.get_cls(
        "player",
        {
            "type": "string",
            "has_allowed_values": True,
            "allowed_values": ["<<", "automatic"],
        },
        version="271",
    )
    assert str(cls.REWIND) == "<<"
    assert str(cls.AUTOMATIC) == "automatic"
    assert cls._set_methods == {"rewind": "<<", "automatic": "automatic"}
    generated, stub = io.StringIO(), io.StringIO()
    settingsgen._write_optional_attrs(
        generated, stub, settingsgen._populate_data(cls, {}, "271")
    )
    assert "REWIND = _FlStringConstant('<<')" in generated.getvalue()
    assert "AUTOMATIC = _FlStringConstant('automatic')" in generated.getvalue()
    assert "def rewind(self) -> None" in stub.getvalue()
    with pytest.raises(ValueError, match="both map to the setter name"):
        flobject._set_method_values(["a-b", "a_b"], "player")


@pytest.mark.parametrize("values", [["<<", "rewind"], ["rewind", "<<"]])
def test_custom_constant_collision_with_automatic_name(
    values, root_player_custom_names
):
    with pytest.raises(ValueError, match="both map to the constant name 'REWIND'"):
        flobject.get_cls(
            "player",
            {"type": "string", "has_allowed_values": True, "allowed_values": values},
            version="271",
        )


def test_custom_allowed_value_names_can_be_extended(monkeypatch):
    monkeypatch.setitem(
        flobject._CUSTOM_ALLOWED_VALUE_NAMES,
        "pattern",
        {"----": "DASHED", "....": "DOTTED"},
    )
    values = ["----", "....", "-.-."]
    cls, _ = flobject.get_cls(
        "pattern",
        {"type": "string", "has_allowed_values": True, "allowed_values": values},
        version="271",
    )
    assert str(cls.DASHED) == "----"
    assert str(cls.DOTTED) == "...."
    assert cls._set_methods == {"dashed": "----", "dotted": "....", "____": "-.-."}
    assert "____" not in cls.__dict__


def test_custom_setter_collision_with_unmapped_value(monkeypatch):
    monkeypatch.setitem(
        flobject._CUSTOM_ALLOWED_VALUE_NAMES, "pattern", {"----": "SOLID"}
    )
    assert flobject._set_method_values(
        ["----", "solid", "other"], "pattern", "pattern"
    ) == {"other": "other"}


@pytest.mark.parametrize("names", [{"a": "SAME", "b": "SAME"}, {"a": "not valid"}])
def test_invalid_custom_allowed_value_names_raise(monkeypatch, names):
    monkeypatch.setitem(flobject._CUSTOM_ALLOWED_VALUE_NAMES, "pattern", names)
    with pytest.raises(ValueError, match="constant name"):
        flobject.get_cls(
            "pattern",
            {
                "type": "string",
                "has_allowed_values": True,
                "allowed_values": ["a", "b"],
            },
            version="271",
        )


def test_set_uses_precomputed_set_methods():
    cls, _ = flobject.get_cls(
        "node",
        {
            "type": "string",
            "has_allowed_values": True,
            "allowed_values": ["a-b", "_setting", "other"],
        },
        version="271",
    )
    assert cls._set_methods == {"a_b": "a-b", "_setting_": "_setting", "other": "other"}

    state = []

    class ValueProxy:
        def get_attrs(self, path, attrs, recursive=False):
            return {
                attr: ["a-b", "other"] if attr == "allowed-values" else True
                for attr in attrs
            }

        def get_var(self, path):
            return "a-b"

        def set_var(self, path, value):
            state.append(value)

    setting = cls("node")
    setting.set_flproxy(ValueProxy())
    assert setting.get() == "a-b"
    assert {"a_b", "other"} <= set(dir(setting.set))
    assert "_setting_" not in dir(setting.set)
    with pytest.raises(AttributeError, match="has no method '_setting_'"):
        setting.set._setting_
    setting.set.a_b()
    assert state == ["a-b"]


@pytest.mark.parametrize("dynamic_values", [None, "laminar"])
def test_non_list_dynamic_allowed_values_allow_nothing(dynamic_values):
    cls, _ = flobject.get_cls(
        "node",
        {"type": "string", "has_allowed_values": True, "allowed_values": ["laminar"]},
        version="271",
    )

    class ValueProxy:
        def get_attrs(self, path, attrs, recursive=False):
            return {
                attr: dynamic_values if attr == "allowed-values" else True
                for attr in attrs
            }

    setting = cls("node")
    setting.set_flproxy(ValueProxy())
    assert setting.allowed_values() is None
    assert "laminar" not in dir(setting.set)
    with pytest.raises(AttributeError, match="has no method 'laminar'"):
        setting.set.laminar
    assert not setting.LAMINAR.is_active()


@pytest.mark.parametrize(
    ("value", "name"),
    [
        ("Class", "class_"),
        ("2d", "case_2d"),
        ("", "empty_string"),
        ("_setting", "_setting_"),
        ("_dynamic_allowed_values", "_dynamic_allowed_values_"),
        ("__class__", "__class___"),
    ],
)
def test_set_method_name_edge_cases(value, name):
    cls, _ = flobject.get_cls(
        "node",
        {"type": "string", "has_allowed_values": True, "allowed_values": [value]},
        version="271",
    )
    state = []

    class ValueProxy:
        def get_attrs(self, path, attrs, recursive=False):
            return {
                attr: [value] if attr == "allowed-values" else True for attr in attrs
            }

        def set_var(self, path, new_value):
            state.append(new_value)

    setting = cls("node")
    setting.set_flproxy(ValueProxy())
    assert name in dir(setting.set)
    getattr(setting.set, name)()
    assert state == [value]


@pytest.mark.parametrize("allowed_values", ["laminar", ("laminar",), ["laminar", 1]])
def test_static_allowed_values_must_be_list_of_str(allowed_values):
    with pytest.raises(TypeError, match=r"list\[str\]"):
        flobject.get_cls(
            "node",
            {
                "type": "string",
                "has_allowed_values": True,
                "allowed_values": allowed_values,
            },
            version="271",
        )


def test_v261_htc_calculation_method_dict_allowed_values():
    info = {
        "type": "string",
        "has_allowed_values": True,
        "allowed_values": {"label": "tref"},
    }

    def parent_chain(names):
        parent = None
        for name in names:
            parent = type(
                name,
                (),
                {
                    "fluent_name": name,
                    "_parent_class": parent,
                    "exposure_level": ExposureLevel.STABLE,
                },
            )
        return parent

    parent = parent_chain(["setup", "models", "system-coupling", "htc"])
    with pytest.warns(PyFluentUserWarning, match="using its values"):
        cls, _ = flobject.get_cls("calculation-method", info, parent, version="261")
    assert cls._static_allowed_values == ["tref"]
    assert str(cls.TREF) == "tref"
    assert cls._set_methods == {"tref": "tref"}
    assert info["allowed_values"] == {"label": "tref"}
    generated, stub = io.StringIO(), io.StringIO()
    settingsgen._write_optional_attrs(
        generated, stub, settingsgen._populate_data(cls, {}, "261")
    )
    assert "_static_allowed_values = ['tref']" in generated.getvalue()
    assert "TREF = _FlStringConstant('tref')" in generated.getvalue()

    other_parent = parent_chain(["setup", "models", "other", "htc"])
    for version, test_parent, name in (
        ("271", parent, "calculation-method"),
        ("261", other_parent, "calculation-method"),
        ("261", parent, "other"),
    ):
        with pytest.raises(TypeError, match=r"list\[str\]"):
            flobject.get_cls(name, info, test_parent, version=version)


@pytest.mark.parametrize("info", [{"allowed_values": []}, {}])
def test_empty_static_allowed_values_use_plain_mixin(info):
    cls, _ = flobject.get_cls(
        "node", {"type": "string", "has_allowed_values": True, **info}, version="271"
    )
    assert issubclass(cls, flobject.AllowedValuesMixin)
    assert not issubclass(cls, flobject._StaticStringAllowedValuesMixin)


def test_string_list_uses_get_state():
    cls, _ = flobject.get_cls(
        "node", {"type": "string-list", "has_allowed_values": True}, version="271"
    )

    class ValueProxy:
        def get_attrs(self, path, attrs, recursive=False):
            return {attr: True for attr in attrs}

        def get_var(self, path):
            return ["one", "two"]

    setting = cls("node")
    setting.set_flproxy(ValueProxy())
    assert not hasattr(setting, "get")
    assert setting.get_state() == ["one", "two"]


def test_get_cls_list_command_name_handling_by_version():
    info = {
        "type": "named-object",
        "user_creatable": True,
        "object_type": {"type": "group"},
        "commands": {
            "list": {"type": "command"},
            "list-properties": {"type": "command"},
        },
    }

    cls_251, _ = flobject.get_cls("n-1", info, version="251")
    assert "list" not in cls_251.command_names
    assert "list_properties" not in cls_251.command_names
    assert any(name.startswith("list") for name in cls_251.command_names)

    cls_261, _ = flobject.get_cls("n-1", info, version="261")
    assert "list" in cls_261.command_names
    assert "list_properties" in cls_261.command_names


def test_get_cls_argument_docstring_uses_real_newlines():
    cls, _ = flobject.get_cls(
        "do-work",
        {
            "type": "command",
            "arguments": {
                "arg-1": {"type": "real", "help": "first argument"},
            },
        },
        version="271",
    )

    assert "Parameters\n----------\n" in cls.__doc__
    assert "arg_1 : real\n" in cls.__doc__
    assert "\\n" not in cls.__doc__


@pytest.mark.parametrize("action_type", ["command", "query"])
def test_get_cls_argument_docstring_uses_callable_names(monkeypatch, action_type):
    monkeypatch.setattr(flobject, "_bases_by_class", {})
    flobject.get_cls(
        "file-name", {"type": "file", "file_purpose": "output"}, version="271"
    )
    cls, _ = flobject.get_cls(
        "read-case",
        {
            "type": action_type,
            "arguments": {
                "file-name": {"type": "file", "file_purpose": "input"},
                "part-2": {"type": "string"},
                "path": {"type": "string"},
            },
        },
        version="271",
    )

    assert cls._child_classes["file_name"].__name__ == "file_name_1"
    assert cls.argument_names == ["file_name", "part_2", "path_1"]
    assert "    file_name : str\n" in cls.__doc__
    assert "    file_name_1 : str\n" not in cls.__doc__
    assert "    part_2 : str\n" in cls.__doc__
    assert "    path_1 : str\n" in cls.__doc__


def test_create_generated_class_returns_context():
    cls, parent_attr_name, taboo, user_creatable = flobject._create_generated_class(
        "",
        {"type": "group", "help": "root"},
        parent=None,
        version="271",
        parent_taboo=None,
    )

    assert cls.__name__ == "root"
    assert parent_attr_name == "root"
    assert user_creatable is False
    assert cls.exposure_level == ExposureLevel.STABLE
    assert "command_names" in taboo


def test_set_generated_return_type_helper():
    legacy_cls = type("legacy", (), {})
    flobject._set_generated_return_type(legacy_cls, {"return_type": "real"}, "")
    assert legacy_cls.return_type == "object"

    current_cls = type("current", (), {})
    flobject._set_generated_return_type(current_cls, {"return_type": "real"}, "271")
    assert current_cls.return_type == "real"

    no_return_cls = type("no_return", (), {})
    flobject._set_generated_return_type(no_return_cls, {}, "271")
    assert not hasattr(no_return_cls, "return_type")


def test_set_generated_child_object_type_helper():
    parent_cls = type(
        "parent",
        (),
        {"exposure_level": ExposureLevel.STABLE, "fluent_name": "parent"},
    )
    flobject._set_generated_child_object_type(
        parent_cls,
        {"object_type": {"type": "group"}},
        "271",
    )

    assert issubclass(parent_cls.child_object_type, flobject.Group)
    child = parent_cls.child_object_type("child-name")
    assert child.get_name() == "child-name"


def test_register_generated_commands_section_filters_exit_and_create():
    cls = type(
        "test_parent",
        (),
        {"_child_classes": {}, "exposure_level": ExposureLevel.STABLE},
    )
    info = {
        "commands": {
            "create": {"type": "command"},
            "delete": {"type": "command"},
            "exit": {"type": "command"},
        }
    }

    flobject._register_generated_commands_section(
        cls,
        info,
        taboo=set(),
        version="271",
        user_creatable=False,
    )

    assert "delete" in cls.command_names
    assert "create" not in cls.command_names
    assert "exit" not in cls.command_names


def test_exposure_level_filtering(monkeypatch):
    """Test that beta/alpha objects are hidden by default and revealed by activation."""
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)

    class ExposureRoot(Group):
        children = {
            "stable-child": Real,
            "beta-child": Real,
            "alpha-child": Real,
        }

        @classmethod
        def get_static_info(cls):
            return {
                "type": "group",
                "children": {
                    "stable-child": {"type": "real"},
                    "beta-child": {"type": "real", "api_exposure_level": "beta"},
                    "alpha-child": {"type": "real", "api_exposure_level": "alpha"},
                },
            }

    class ExposureProxy(Proxy):
        root = ExposureRoot

    r = flobject.get_root(ExposureProxy(), version="271")

    assert "set_exposure_level" in dir(r)

    # Default state
    assert "stable_child" in dir(r)
    assert "beta_child" not in dir(r)
    assert "alpha_child" not in dir(r)

    with pytest.raises(AttributeError):
        _ = r.beta_child
    with pytest.raises(AttributeError):
        _ = r.alpha_child

    # Activate beta
    r.set_exposure_level(ExposureLevel.BETA)
    assert "beta_child" in dir(r)
    assert "alpha_child" not in dir(r)
    assert r.beta_child
    with pytest.raises(AttributeError):
        _ = r.alpha_child

    # Activate alpha
    r.set_exposure_level(ExposureLevel.ALPHA)
    assert "beta_child" in dir(r)
    assert "alpha_child" in dir(r)
    assert r.beta_child
    assert r.alpha_child

    # Again stable
    r.set_exposure_level(ExposureLevel.STABLE)
    assert "beta_child" not in dir(r)
    assert "alpha_child" not in dir(r)

    # Class generation is unaffected
    root_cls = type(r)
    assert root_cls.__name__ == "root"
    root_child_classes = root_cls._child_classes
    assert "stable_child" in root_child_classes
    assert "beta_child" in root_child_classes
    assert "alpha_child" in root_child_classes
    assert root_child_classes["stable_child"].exposure_level == ExposureLevel.STABLE
    assert root_child_classes["beta_child"].exposure_level == ExposureLevel.BETA
    assert root_child_classes["alpha_child"].exposure_level == ExposureLevel.ALPHA


def test_exposure_level_filtering_named_object_commands(monkeypatch):
    """Test that beta/alpha commands and queries on NamedObject and ListObject are filtered."""
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)

    class ExposureNamedRoot(Group):
        @classmethod
        def get_static_info(cls):
            return {
                "type": "group",
                "children": {
                    "n-1": {
                        "type": "named-object",
                        "user_creatable": True,
                        "object_type": {"type": "group"},
                        "commands": {
                            "stable-cmd": {"type": "command", "arguments": {}},
                            "beta-cmd": {
                                "type": "command",
                                "arguments": {},
                                "api_exposure_level": "beta",
                            },
                            "alpha-cmd": {
                                "type": "command",
                                "arguments": {},
                                "api_exposure_level": "alpha",
                            },
                        },
                    },
                    "l-1": {
                        "type": "list-object",
                        "object_type": {"type": "group"},
                        "commands": {
                            "stable-cmd": {"type": "command", "arguments": {}},
                            "beta-cmd": {
                                "type": "command",
                                "arguments": {},
                                "api_exposure_level": "beta",
                            },
                        },
                    },
                },
            }

    class ExposureProxy(Proxy):
        root = ExposureNamedRoot

    r = flobject.get_root(ExposureProxy(), version="271")

    # Default state
    assert "stable_cmd" in dir(r.n_1)
    assert "beta_cmd" not in dir(r.n_1)
    assert "alpha_cmd" not in dir(r.n_1)
    with pytest.raises(AttributeError):
        _ = r.n_1.beta_cmd
    with pytest.raises(AttributeError):
        _ = r.n_1.alpha_cmd

    assert "stable_cmd" in dir(r.l_1)
    assert "beta_cmd" not in dir(r.l_1)
    with pytest.raises(AttributeError):
        _ = r.l_1.beta_cmd

    # Activate beta
    r.set_exposure_level(ExposureLevel.BETA)
    assert "beta_cmd" in dir(r.n_1)
    assert "alpha_cmd" not in dir(r.n_1)
    assert r.n_1.beta_cmd
    with pytest.raises(AttributeError):
        _ = r.n_1.alpha_cmd
    assert "beta_cmd" in dir(r.l_1)
    assert r.l_1.beta_cmd

    # Activate alpha
    r.set_exposure_level(ExposureLevel.ALPHA)
    assert "alpha_cmd" in dir(r.n_1)
    assert r.n_1.alpha_cmd
    assert r.n_1.beta_cmd
    assert r.l_1.beta_cmd


def test_exposure_level_filtering_complete_hierarchy(monkeypatch):
    """Test exposure-level filtering across a complete hierarchy."""
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)

    class _StubCmd(Command):
        """Stub command/query for proxy-side is_active() resolution."""

        arguments = {}

        def cb(self):
            pass

    class CompleteHierarchyRoot(Group):
        class SomeNamedObj(NamedObject):
            class NOType(Group):
                children = {}

            child_object_type = NOType

        children = {
            "stable-param": Real,
            "beta-param": Real,
            "alpha-param": Real,
            "named-obj": SomeNamedObj,
        }
        commands = {
            "stable-cmd": _StubCmd,
            "beta-cmd": _StubCmd,
            "alpha-cmd": _StubCmd,
            "stable-qry": _StubCmd,
            "beta-qry": _StubCmd,
            "alpha-qry": _StubCmd,
        }

        @classmethod
        def get_static_info(cls):
            return {
                "type": "group",
                "children": {
                    "stable-param": {"type": "real"},
                    "beta-param": {"type": "real", "api_exposure_level": "beta"},
                    "alpha-param": {"type": "real", "api_exposure_level": "alpha"},
                    "named-obj": {
                        "type": "named-object",
                        "user_creatable": True,
                        "object_type": {"type": "group"},
                        "commands": {
                            "stable-cmd": {"type": "command", "arguments": {}},
                            "beta-cmd": {
                                "type": "command",
                                "arguments": {},
                                "api_exposure_level": "beta",
                            },
                            "alpha-cmd": {
                                "type": "command",
                                "arguments": {},
                                "api_exposure_level": "alpha",
                            },
                        },
                        "queries": {
                            "stable-qry": {"type": "query", "arguments": {}},
                            "beta-qry": {
                                "type": "query",
                                "arguments": {},
                                "api_exposure_level": "beta",
                            },
                            "alpha-qry": {
                                "type": "query",
                                "arguments": {},
                                "api_exposure_level": "alpha",
                            },
                        },
                    },
                },
                "commands": {
                    "stable-cmd": {"type": "command", "arguments": {}},
                    "beta-cmd": {
                        "type": "command",
                        "arguments": {},
                        "api_exposure_level": "beta",
                    },
                    "alpha-cmd": {
                        "type": "command",
                        "arguments": {},
                        "api_exposure_level": "alpha",
                    },
                },
                "queries": {
                    "stable-qry": {"type": "query", "arguments": {}},
                    "beta-qry": {
                        "type": "query",
                        "arguments": {},
                        "api_exposure_level": "beta",
                    },
                    "alpha-qry": {
                        "type": "query",
                        "arguments": {},
                        "api_exposure_level": "alpha",
                    },
                },
            }

    class CompleteProxy(Proxy):
        root = CompleteHierarchyRoot

    r = flobject.get_root(CompleteProxy(), version="271")
    no = r.named_obj

    # Default state
    assert "stable_param" in dir(r)
    assert "beta_param" not in dir(r)
    assert "alpha_param" not in dir(r)
    with pytest.raises(AttributeError):
        _ = r.beta_param
    with pytest.raises(AttributeError):
        _ = r.alpha_param

    assert "stable_cmd" in dir(r)
    assert "beta_cmd" not in dir(r)
    assert "alpha_cmd" not in dir(r)
    with pytest.raises(AttributeError):
        _ = r.beta_cmd
    with pytest.raises(AttributeError):
        _ = r.alpha_cmd

    assert "stable_qry" in dir(r)
    assert "beta_qry" not in dir(r)
    assert "alpha_qry" not in dir(r)
    with pytest.raises(AttributeError):
        _ = r.beta_qry
    with pytest.raises(AttributeError):
        _ = r.alpha_qry

    assert "stable_cmd" in dir(no)
    assert "beta_cmd" not in dir(no)
    assert "alpha_cmd" not in dir(no)
    with pytest.raises(AttributeError):
        _ = no.beta_cmd
    with pytest.raises(AttributeError):
        _ = no.alpha_cmd

    assert "stable_qry" in dir(no)
    assert "beta_qry" not in dir(no)
    assert "alpha_qry" not in dir(no)
    with pytest.raises(AttributeError):
        _ = no.beta_qry
    with pytest.raises(AttributeError):
        _ = no.alpha_qry

    # Activate beta
    r.set_exposure_level(ExposureLevel.BETA)

    assert "beta_param" in dir(r)
    assert "alpha_param" not in dir(r)
    assert r.beta_param
    with pytest.raises(AttributeError):
        _ = r.alpha_param

    assert "beta_cmd" in dir(r)
    assert "alpha_cmd" not in dir(r)
    assert r.beta_cmd
    with pytest.raises(AttributeError):
        _ = r.alpha_cmd

    assert "beta_qry" in dir(r)
    assert "alpha_qry" not in dir(r)
    assert r.beta_qry
    with pytest.raises(AttributeError):
        _ = r.alpha_qry

    assert "beta_cmd" in dir(no)
    assert "alpha_cmd" not in dir(no)
    assert no.beta_cmd
    with pytest.raises(AttributeError):
        _ = no.alpha_cmd

    assert "beta_qry" in dir(no)
    assert "alpha_qry" not in dir(no)
    assert no.beta_qry
    with pytest.raises(AttributeError):
        _ = no.alpha_qry

    # Activate alpha
    r.set_exposure_level(ExposureLevel.ALPHA)

    assert "beta_param" in dir(r)
    assert "alpha_param" in dir(r)
    assert "beta_cmd" in dir(r)
    assert "alpha_cmd" in dir(r)
    assert "beta_qry" in dir(r)
    assert "alpha_qry" in dir(r)
    assert r.beta_param
    assert r.alpha_param
    assert r.beta_cmd
    assert r.alpha_cmd
    assert r.beta_qry
    assert r.alpha_qry

    assert "beta_cmd" in dir(no)
    assert "alpha_cmd" in dir(no)
    assert "beta_qry" in dir(no)
    assert "alpha_qry" in dir(no)
    assert no.beta_cmd
    assert no.alpha_cmd
    assert no.beta_qry
    assert no.alpha_qry

    # Back to stable
    r.set_exposure_level(ExposureLevel.STABLE)

    assert "beta_param" not in dir(r)
    assert "alpha_param" not in dir(r)
    assert "beta_cmd" not in dir(r)
    assert "alpha_cmd" not in dir(r)
    assert "beta_qry" not in dir(r)
    assert "alpha_qry" not in dir(r)

    assert "beta_cmd" not in dir(no)
    assert "alpha_cmd" not in dir(no)
    assert "beta_qry" not in dir(no)
    assert "alpha_qry" not in dir(no)

    assert "stable_param" in dir(r)
    assert "stable_cmd" in dir(r)
    assert "stable_qry" in dir(r)
    assert "stable_cmd" in dir(no)
    assert "stable_qry" in dir(no)
    assert r.stable_param
    assert r.stable_cmd
    assert r.stable_qry
    assert no.stable_cmd
    assert no.stable_qry

    assert "set_exposure_level" in dir(r)
    assert "set_exposure_level" not in dir(no)
    with pytest.raises(AttributeError):
        no.set_exposure_level(ExposureLevel.BETA)

    r.set_exposure_level(ExposureLevel.STABLE)

    active_params = r.get_active_child_names()
    assert "stable_param" in active_params
    assert "beta_param" not in active_params
    assert "alpha_param" not in active_params

    active_cmds = r.get_active_command_names()
    assert "stable_cmd" in active_cmds
    assert "beta_cmd" not in active_cmds
    assert "alpha_cmd" not in active_cmds

    active_qrys = r.get_active_query_names()
    assert "stable_qry" in active_qrys
    assert "beta_qry" not in active_qrys
    assert "alpha_qry" not in active_qrys

    # Activate beta
    r.set_exposure_level(ExposureLevel.BETA)
    active_params = r.get_active_child_names()
    assert "beta_param" in active_params
    assert "alpha_param" not in active_params
    active_cmds = r.get_active_command_names()
    assert "beta_cmd" in active_cmds
    assert "alpha_cmd" not in active_cmds
    active_qrys = r.get_active_query_names()
    assert "beta_qry" in active_qrys
    assert "alpha_qry" not in active_qrys

    # Activate alpha
    r.set_exposure_level(ExposureLevel.ALPHA)
    active_params = r.get_active_child_names()
    assert "beta_param" in active_params
    assert "alpha_param" in active_params
    active_cmds = r.get_active_command_names()
    assert "beta_cmd" in active_cmds
    assert "alpha_cmd" in active_cmds
    active_qrys = r.get_active_query_names()
    assert "beta_qry" in active_qrys
    assert "alpha_qry" in active_qrys

    # Back to stable
    r.set_exposure_level(ExposureLevel.STABLE)
    active_params = r.get_active_child_names()
    assert "beta_param" not in active_params
    assert "alpha_param" not in active_params
    active_cmds = r.get_active_command_names()
    assert "beta_cmd" not in active_cmds
    assert "alpha_cmd" not in active_cmds
    active_qrys = r.get_active_query_names()
    assert "beta_qry" not in active_qrys
    assert "alpha_qry" not in active_qrys


def test_exposure_level_filtering_command_arguments(monkeypatch):
    """Test that beta/alpha command and query arguments are filtered by exposure level."""
    from ansys.fluent.core.module_config import config

    monkeypatch.setattr(config, "_use_runtime_python_classes", True, raising=False)

    class ArgsRoot(Group):
        @classmethod
        def get_static_info(cls):
            return {
                "type": "group",
                "commands": {
                    "my-cmd": {
                        "type": "command",
                        "arguments": {
                            "stable-arg": {"type": "real"},
                            "beta-arg": {"type": "real", "api_exposure_level": "beta"},
                            "alpha-arg": {
                                "type": "real",
                                "api_exposure_level": "alpha",
                            },
                        },
                    },
                },
                "queries": {
                    "my-qry": {
                        "type": "query",
                        "arguments": {
                            "stable-arg": {"type": "real"},
                            "beta-arg": {"type": "real", "api_exposure_level": "beta"},
                            "alpha-arg": {
                                "type": "real",
                                "api_exposure_level": "alpha",
                            },
                        },
                    },
                },
            }

    class ArgsProxy(Proxy):
        root = ArgsRoot

    r = flobject.get_root(ArgsProxy(), version="271")
    cmd = r.my_cmd
    qry = r.my_qry

    for action in (cmd, qry):
        # Default state
        assert "stable_arg" in dir(action)
        assert "beta_arg" not in dir(action)
        assert "alpha_arg" not in dir(action)
        with pytest.raises(AttributeError):
            _ = action.beta_arg
        with pytest.raises(AttributeError):
            _ = action.alpha_arg

    # Activate beta
    r.set_exposure_level(ExposureLevel.BETA)
    for action in (cmd, qry):
        assert "beta_arg" in dir(action)
        assert "alpha_arg" not in dir(action)
        assert action.beta_arg
        with pytest.raises(AttributeError):
            _ = action.alpha_arg

    # Activate alpha
    r.set_exposure_level(ExposureLevel.ALPHA)
    for action in (cmd, qry):
        assert "beta_arg" in dir(action)
        assert "alpha_arg" in dir(action)
        assert action.beta_arg
        assert action.alpha_arg

    # Back to stable
    r.set_exposure_level(ExposureLevel.STABLE)
    for action in (cmd, qry):
        assert "beta_arg" not in dir(action)
        assert "alpha_arg" not in dir(action)
        with pytest.raises(AttributeError):
            _ = action.beta_arg
        with pytest.raises(AttributeError):
            _ = action.alpha_arg
        assert "stable_arg" in dir(action)
        assert action.stable_arg


# The following test is commented out as codegen module is not packaged in the
# install
def _disabled_test_settings_gen():
    info = Proxy().get_static_info()
    cls, _ = flobject.get_cls("", info)
    f = io.StringIO()
    ansys.fluent.core.codegen.settingsgen.write_settings_classes(f, cls, info)
    assert f.getvalue() == '''###
### THIS FILE IS AUTOGENERATED! DO NOT MODIFY!

###
from ansys.fluent.solver.flobject import *

SHASH = "0392eb93ff1d5f9dd50ef9fddc74581ad3e8f74c34c569b6a1a6f1b57753d5ad"

class root(Group):
    """
    Root class
    """
    fluent_name = ""
    child_names = \\
        ['g_1', 'n_1', 'l_1']

    class g_1(Group):
        """
        'g_1' child of 'root' object
        """
        fluent_name = "g-1"
        child_names = \\
            ['r_1', 'i_2', 'b_3', 's_4']

        class r_1(Real):
            """
            'r_1' child of 'g_1' object
            """
            fluent_name = "r-1"

        class i_2(Integer):
            """
            'i_2' child of 'g_1' object
            """
            fluent_name = "i-2"

        class b_3(Boolean):
            """
            'b_3' child of 'g_1' object
            """
            fluent_name = "b-3"

        class s_4(String):
            """
            's_4' child of 'g_1' object
            """
            fluent_name = "s-4"

    class n_1(NamedObject):
        """
        'n_1' child of 'root' object
        """
        fluent_name = "n-1"

        class child_object_type(Group):
            """
            'child_object_type' child of 'n_1' object
            """
            fluent_name = "child-object-type"
            child_names = \\
                ['rl_1', 'sl_1']

            class rl_1(RealList):
                """
                'rl_1' child of 'child_object_type' object
                """
                fluent_name = "rl-1"

            class sl_1(StringList):
                """
                'sl_1' child of 'child_object_type' object
                """
                fluent_name = "sl-1"

    class l_1(ListObject):
        """
        'l_1' child of 'root' object
        """
        fluent_name = "l-1"

        class child_object_type(Group):
            """
            'child_object_type' child of 'l_1' object
            """
            fluent_name = "child-object-type"
            child_names = \\
                ['il_1', 'bl_1']

            class il_1(IntegerList):
                """
                'il_1' child of 'child_object_type' object
                """
                fluent_name = "il-1"

            class bl_1(BooleanList):
                """
                'bl_1' child of 'child_object_type' object
                """
                fluent_name = "bl-1"
    command_names = \\
        ['c_1']

    class c_1(Command):
        """
        Command1 class

        Parameters
        ----------
            a_1 : real
                'a_1' child of 'c_1' object
            a_2 : bool
                'a_2' child of 'c_1' object

        """
        fluent_name = "c-1"
        argument_names = \\
            ['a_1', 'a_2']

        class a_1(Real):
            """
            'a_1' child of 'c_1' object
            """
            fluent_name = "a-1"

        class a_2(Boolean):
            """
            'a_2' child of 'c_1' object
            """
            fluent_name = "a-2"
'''  # noqa: W293


@pytest.mark.fluent_version("latest")
def test_accessor_methods_on_settings_object(static_mixer_settings_session):
    solver = static_mixer_settings_session

    existing = solver.file.read.file_type.get_attr("allowed-values")
    modified = solver.file.read.file_type.allowed_values()
    assert existing == modified

    existing = solver.file.read.file_type.get_attr("read-only?", bool)
    modified = solver.file.read.file_type.is_read_only()

    assert existing == modified

    velocity_inlet = solver.setup.boundary_conditions.velocity_inlet
    existing = velocity_inlet.get_attr("user-creatable?", bool)
    modified = velocity_inlet.user_creatable()
    assert existing == modified

    turbulent_viscosity_ratio = velocity_inlet[
        "inlet1"
    ].turbulence.turbulent_viscosity_ratio

    if solver.get_fluent_version() >= FluentVersion.v251:
        path = '<session>.settings.setup.boundary_conditions.velocity_inlet["inlet1"].turbulence.turbulent_viscosity_ratio'
    else:
        path = '<session>.setup.boundary_conditions.velocity_inlet["inlet1"].turbulence.turbulent_viscosity_ratio'
    name = "turbulent_viscosity_ratio"

    assert turbulent_viscosity_ratio.python_path == path
    assert turbulent_viscosity_ratio.python_name == name

    assert turbulent_viscosity_ratio.default_value() == 10
    assert turbulent_viscosity_ratio.get_attr("min") == 0

    assert turbulent_viscosity_ratio.get_attr("max") is False
    assert turbulent_viscosity_ratio.max() is None

    default_attrs = solver.setup.boundary_conditions.velocity_inlet["inlet1"].get_attrs(
        ["default"], recursive=True
    )
    assert count_key_recursive(default_attrs, "default") > 5

    mesh = solver.results.graphics.mesh.create("mesh-1")
    assert not mesh.name.is_read_only()

    assert solver.results.graphics.mesh.get_object_names() == ["mesh-1"]

    solver.results.graphics.mesh["mesh-1"].rename("mesh_new")
    assert solver.results.graphics.mesh.get_object_names() == ["mesh_new"]

    solver.results.graphics.mesh.rename(new="mesh_242", old="mesh_new")
    assert solver.results.graphics.mesh.get_object_names() == ["mesh_242"]


@pytest.mark.fluent_version("latest")
def test_accessor_methods_on_settings_object_types(static_mixer_settings_session):
    solver = static_mixer_settings_session

    allowed = solver.setup.general.solver.type.allowed_values()

    assert isinstance(allowed, list)
    assert len(allowed) > 0
    assert all(isinstance(v, str) and len(v) > 0 for v in allowed)
    accuracy_control = (
        solver.setup.models.discrete_phase.numerics.tracking.accuracy_control
    )
    max_refinements = accuracy_control.max_num_refinements

    assert max_refinements.min() == 0
    assert max_refinements.max() == 1000000
    assert max_refinements.get_attr("max") == 1000000


@pytest.mark.fluent_version("latest")
def test_find_children_from_fluent_solver_session(static_mixer_settings_session):
    setup_children = find_children(static_mixer_settings_session.setup)
    load_mixer = static_mixer_settings_session.setup
    assert len(setup_children) >= 18514

    viscous = load_mixer.models.viscous
    assert len(find_children(viscous, "prod*")) > 0

    assert any(
        path
        for path in find_children(
            load_mixer.boundary_conditions.pressure_outlet, "*_dir_*"
        )
        if path.endswith("geom_dir_spec")
    )

    assert set(
        find_children(load_mixer.materials.fluid["air"].density.piecewise_polynomial)
    ) >= {
        "range/minimum",
        "range/maximum",
        "range/coefficients",
    }


def test_settings_wild_card_access(new_solver_session) -> None:
    solver = new_solver_session

    case_path = download_file("elbow_source_terms.cas.h5", "pyfluent/mixing_elbow")
    solver.file.read_case(file_name=case_path)

    solver.solution.initialization.hybrid_initialize()

    if solver.get_fluent_version() >= FluentVersion.v251:
        assert (
            solver.setup.boundary_conditions.velocity_inlet[
                "*1"
            ].momentum.velocity_magnitude.value()["inlet1"]["momentum"][
                "velocity_magnitude"
            ][
                "value"
            ]
            == solver.setup.boundary_conditions.velocity_inlet[
                "inlet1"
            ].momentum.velocity.value()
        )
    else:
        assert (
            solver.setup.boundary_conditions.velocity_inlet[
                "*1"
            ].momentum.velocity.value()["inlet1"]["momentum"]["velocity"]["value"]
            == solver.setup.boundary_conditions.velocity_inlet[
                "inlet1"
            ].momentum.velocity.value()
        )

    assert solver.setup.boundary_conditions.wall["*"]()

    with pytest.raises(AttributeError) as msg:
        solver.setup.boundary_conditions.velocity_inlet["*1"].inlet1()
    assert msg.value.args[0] == "'velocity_inlet' has no attribute 'inlet1'.\n"

    with pytest.raises(KeyError) as msg:
        solver.setup.boundary_conditions.velocity_inlet["inlet-1"]
    assert (
        msg.value.args[0] == "'velocity_inlet' has no attribute 'inlet-1'.\n"
        "The most similar names are: inlet1, inlet2"
    )


@pytest.mark.fluent_version(">=25.1")
def test_settings_matching_names(new_solver_session) -> None:
    solver = new_solver_session

    case_path = download_file("elbow_source_terms.cas.h5", "pyfluent/mixing_elbow")
    solver.file.read_case(file_name=case_path)

    solver.solution.initialization.hybrid_initialize()

    with pytest.raises(AttributeError) as msg:
        solver.setup.mod

    assert msg.value.args[0].startswith("'setup' object has no attribute 'mod'.")

    with pytest.warns(PyFluentDeprecationWarning):
        with pytest.raises(ValueError) as msg:
            solver.setup.models.viscous.model = "k_epsilon"

    assert (
        msg.value.args[0] == "'model' has no attribute 'k_epsilon'.\n"
        "The most similar names are: k-epsilon"
    )


def test_settings_api_names_exception(new_solver_session):
    solver = new_solver_session

    case_path = download_file("mixing_elbow.msh.h5", "pyfluent/mixing_elbow")
    solver.file.read_case(file_name=case_path)

    with pytest.raises(RuntimeError):
        solver.setup.boundary_conditions["cold-inlet"].name = "hot-inlet"


def test_accessor_methods_on_settings_objects(new_solver_session):
    solver = new_solver_session
    root = solver.settings

    nodes = {}
    expected_type_list = [
        "Boolean",
        "String",
        "Real",
        "Integer",
        "RealList",
        "ListObject",
    ]
    type_list = expected_type_list.copy()

    get_child_nodes(root, nodes, type_list)

    for type_data in expected_type_list:
        if type_data == "Boolean":
            assert {
                "is_active",
                "is_read_only",
                "default_value",
                "get_state",
                "set_state",
            }.issubset(set(dir(nodes[type_data])))
            assert nodes[type_data].is_read_only() in [True, False]
            assert nodes[type_data].is_active() in [True, False]

        elif type_data in ["Integer", "Real", "IntegerList", "RealList"]:
            assert {
                "is_active",
                "is_read_only",
                "default_value",
                "get_state",
                "set_state",
                "min",
                "max",
            }.issubset(set(dir(nodes[type_data])))
            assert not {"allowed_values"}.issubset(set(dir(nodes[type_data])))
            assert nodes[type_data].is_read_only() in [True, False]
            assert nodes[type_data].is_active() in [True, False]

        elif type_data in ["String", "StringList", "Filename"]:
            assert {
                "is_active",
                "is_read_only",
                "default_value",
                "get_state",
                "set_state",
                "allowed_values",
            }.issubset(set(dir(nodes[type_data])))
            assert not {"min", "max"}.issubset(set(dir(nodes[type_data])))
            assert nodes[type_data].is_read_only() in [True, False]
            assert nodes[type_data].is_active() in [True, False]

        elif type_data == "ListObject":
            assert {"is_active", "is_read_only", "get_state", "set_state"}.issubset(
                set(dir(nodes[type_data]))
            )
            assert nodes[type_data].is_read_only() in [True, False]
            assert nodes[type_data].is_active() in [True, False]


def get_child_nodes(node, nodes, type_list):
    if node.is_active():
        if isinstance(node, flobject.Group):
            for item in node.child_names:
                get_child_nodes(getattr(node, item), nodes, type_list)
        else:
            node_type = node.__class__.__bases__[0].__name__
            if node_type in type_list:
                type_list.remove(node_type)
                nodes[node_type] = node
                if not type_list:
                    return


def test_parent_class_attributes(static_mixer_settings_session):
    solver = static_mixer_settings_session
    assert solver.setup.models.energy.enabled
    with pytest.raises(AttributeError):
        solver.setup.models.energy.__class__.enabled


def _check_vector_units(obj, units):
    assert obj.units() == units
    state_with_units = obj.state_with_units()
    state = obj.get_state()
    assert len(state_with_units) == 2
    assert len(state) == len(state_with_units[0])
    assert all(x == y for x, y in zip(state, state_with_units[0]))
    assert units == state_with_units[1]
    assert obj.as_quantity() == ansys.units.Quantity(obj.get_state(), units)


@pytest.mark.fluent_version(">=24.2, !=26.1")
def test_ansys_units_integration(mixing_elbow_settings_session):
    solver = mixing_elbow_settings_session
    assert isinstance(solver.settings.state_with_units(), dict)
    hot_inlet = solver.setup.boundary_conditions.velocity_inlet["hot-inlet"]
    turbulence = hot_inlet.turbulence
    turbulence.turbulent_specification.set_state("Intensity and Hydraulic Diameter")
    hydraulic_diameter = turbulence.hydraulic_diameter
    hydraulic_diameter.set_state("1 [in]")
    assert hydraulic_diameter() == "1 [in]"
    assert hydraulic_diameter.as_quantity() is None
    assert hydraulic_diameter.state_with_units() == ("1 [in]", "m")
    assert hydraulic_diameter.units() == "m"
    turbulent_intensity = turbulence.turbulent_intensity
    turbulent_intensity.set_state(0.2)
    assert turbulent_intensity() == 0.2
    assert turbulent_intensity.as_quantity() == ansys.units.Quantity(0.2, "")
    turbulent_intensity.set_state(ansys.units.Quantity(0.1, ""))
    assert turbulent_intensity.state_with_units() == (0.1, "")
    hydraulic_diameter.set_state(1)
    assert hydraulic_diameter.as_quantity() == ansys.units.Quantity(1, "m")
    assert hydraulic_diameter.state_with_units() == (1.0, "m")
    assert hydraulic_diameter.units() == "m"
    hydraulic_diameter.set_state(ansys.units.Quantity(1, "in"))
    assert hydraulic_diameter.as_quantity() == ansys.units.Quantity(0.0254, "m")
    assert hydraulic_diameter.state_with_units() == (0.0254, "m")
    assert hydraulic_diameter.units() == "m"
    assert hydraulic_diameter() == 0.0254
    velocity = ansys.units.Quantity(
        12.0, ansys.units.UnitRegistry().ft
    ) / ansys.units.Quantity(3.0, ansys.units.UnitRegistry().s)
    hot_inlet.momentum.velocity.value.set_state(velocity)
    assert hot_inlet.momentum.velocity.value.as_quantity() == velocity
    velocity = (1.0, "m s^-1")
    hot_inlet.momentum.velocity.set_state(velocity)
    assert hot_inlet.momentum.velocity.value.state_with_units() == velocity
    velocity = ansys.units.Quantity(12.0, "m s^-1")
    hot_inlet.momentum.velocity.set_state(velocity)
    assert hot_inlet.momentum.velocity.value() == velocity.value
    assert hot_inlet.momentum.velocity.value.as_quantity() == velocity
    assert hot_inlet.momentum.velocity.state_with_units() == {
        "option": "value",
        "value": (12.0, "m s^-1"),
    }
    # https://github.com/ansys/pyfluent/issues/3738
    # clip_factor = solver.setup.models.viscous.options.production_limiter.clip_factor
    # clip_factor.set_state(1.2)
    # assert clip_factor() == 1.2
    # assert clip_factor.as_quantity() == ansys.units.Quantity(1.2, "")
    # assert clip_factor.state_with_units() == (1.2, "")
    # assert clip_factor.units() == ""
    # clip_factor.set_state(ansys.units.Quantity(1.8, ""))
    # assert clip_factor.as_quantity() == ansys.units.Quantity(1.8, "")
    # assert clip_factor.state_with_units() == (1.8, "")
    # assert clip_factor.units() == ""

    _check_vector_units(
        solver.setup.general.operating_conditions.reference_pressure_location, "m"
    )
    _check_vector_units(
        solver.setup.reference_frames[
            "global"
        ].initial_state.orientation.first_axis.axis_to.vector,
        "",
    )


def test_ansys_units_integration_nested_state(mixing_elbow_settings_session):
    solver = mixing_elbow_settings_session

    hot_inlet = solver.setup.boundary_conditions.velocity_inlet["hot-inlet"]

    assert hot_inlet.state_with_units() == {
        "momentum": {
            "initial_gauge_pressure": {"option": "value", "value": (0, "Pa")},
            "reference_frame": "Absolute",
            "velocity": {"option": "value", "value": (0, "m s^-1")},
            "velocity_specification_method": "Magnitude, Normal to Boundary",
        },
        "name": "hot-inlet",
        "turbulence": {
            "turbulent_intensity": (0.05, ""),
            "turbulent_specification": "Intensity and Viscosity Ratio",
            "turbulent_viscosity_ratio": (10, None),
        },
    } or {
        "momentum": {
            "initial_gauge_pressure": {"option": "value", "value": (0, "Pa")},
            "reference_frame": "Absolute",
            "velocity": {"option": "value", "value": (0, "m s^-1")},
            "velocity_specification_method": "Magnitude, Normal to Boundary",
        },
        "name": "hot-inlet",
        "turbulence": {
            "turbulent_specification": "Intensity and Viscosity Ratio",
            "turbulent_intensity": (0.05, ""),
            "turbulent_viscosity_ratio": (10, None),
        },
    }


def test_bug_1001124_quantity_assignment(mixing_elbow_settings_session):
    speed = ansys.units.Quantity(100, "m s^-1")
    solver = mixing_elbow_settings_session
    solver.setup.boundary_conditions.velocity_inlet[
        "hot-inlet"
    ].momentum.velocity.value.set_state(speed.value)
    assert (
        solver.setup.boundary_conditions.velocity_inlet[
            "hot-inlet"
        ].momentum.velocity.value()
        == speed.value
    )
    solver.setup.boundary_conditions.velocity_inlet[
        "hot-inlet"
    ].momentum.velocity.set_state(speed)
    assert (
        solver.setup.boundary_conditions.velocity_inlet[
            "hot-inlet"
        ].momentum.velocity.value()
        == speed.value
    )


def test_assert_type():
    types = [
        bool,
        int,
        flobject.RealType,
        str,
        flobject.BoolListType,
        flobject.IntListType,
        flobject.RealListType,
        flobject.StringListType,
        flobject.RealVectorType,
        flobject.DictStateType,
    ]
    vals = [
        False,
        1,
        1.0,
        "a",
        [False, True],
        [1, 2],
        [1.0, 2.0],
        ["a", "b"],
        (1.0, 2.0, 3.0),
        {"a": 1},
    ]
    subtypes = {
        bool: (int,),
        str: (flobject.RealType,),
        flobject.BoolListType: (flobject.IntListType,),
        flobject.StringListType: (flobject.RealListType,),
    }
    for i_t, tp in enumerate(types):
        for i_v, val in enumerate(vals):
            if i_t == i_v:
                flobject.assert_type(val, tp)
            else:
                subtype = subtypes.get(types[i_v])
                if subtype and types[i_t] in subtype:
                    flobject.assert_type(val, tp)
                else:
                    with pytest.raises(TypeError):
                        flobject.assert_type(val, tp)


def test_static_info_hash_identity(new_solver_session):
    solver = new_solver_session
    hash1 = _gethash(solver._settings_service.get_static_info())
    hash2 = _gethash(solver._settings_service.get_static_info())
    assert hash1 == hash2


def test_no_hash_mismatch(new_solver_session, caplog):
    caplog.clear()
    new_solver_session.setup
    assert all(["Mismatch" not in record.message for record in caplog.records])


def test_default_argument_names_for_commands(static_mixer_settings_session):
    solver = static_mixer_settings_session

    if solver.get_fluent_version() >= FluentVersion.v251:
        assert set(solver.results.graphics.contour.command_names).issuperset(
            {
                "create",
                "delete",
                "rename",
                "make_a_copy",
                "display",
                "add_to_graphics",
                "clear_history",
            }
        )
    else:
        assert set(solver.results.graphics.contour.command_names).issuperset(
            {
                "delete",
                "rename",
                "make_a_copy",
                "display",
                "copy",
                "add_to_graphics",
                "clear_history",
            }
        )

    assert set(solver.results.graphics.contour.rename.argument_names) == {"new", "old"}
    assert solver.results.graphics.contour.delete.argument_names == ["name_list"]
    # The following is the default behavior when no arguments are associated with the command.
    if solver.get_fluent_version() < FluentVersion.v261:
        assert solver.results.graphics.contour.list_1.argument_names == []
    else:
        assert solver.results.graphics.contour.list.argument_names == []


@pytest.mark.fluent_version(">=25.1")
def test_bc_set_state_performance(static_mixer_settings_session, monkeypatch):
    solver = static_mixer_settings_session

    mock_interceptor = MockTracingInterceptor()

    with monkeypatch.context() as m:
        m.setattr(TracingInterceptor, "_intercept_call", mock_interceptor)
        solver.setup.boundary_conditions.velocity_inlet["inlet1"] = {
            "momentum": {"velocity_magnitude": 11.0}
        }

    calls = mock_interceptor.get_traced_calls()
    assert len(calls) == 7
    is_v1 = solver.get_fluent_version() > FluentVersion.v261
    service = (
        "/ansys.api.fluent.v0.settings.Settings/"
        if not is_v1
        else "/ansys.api.fluent.v1.settings.Settings/"
    )
    set_var_method = "SetState" if is_v1 else "SetVar"
    assert calls[0].method == service + "GetObjectNames"
    assert calls[0].request.path_info.path == "setup/boundary-conditions/velocity-inlet"
    assert all(call.method == service + "GetAttrs" for call in calls[1:6])
    assert all(call.request.attrs == ["active?"] for call in calls[1:6])
    assert [call.request.path_info.path for call in calls[1:6]] == [
        "",
        "setup",
        "setup/boundary-conditions",
        "setup/boundary-conditions/velocity-inlet",
        "setup/boundary-conditions/velocity-inlet/inlet1",
    ]
    assert calls[6].method == service + set_var_method
    assert (
        calls[6].request.path_info.path
        == "setup/boundary-conditions/velocity-inlet/inlet1"
    )

    assert (
        solver.setup.boundary_conditions.velocity_inlet[
            "inlet1"
        ].momentum.velocity_magnitude.value()
        == 11.0
    )


@pytest.mark.fluent_version(">=25.1")
def test_get_completer_info(static_mixer_settings_session):
    solver = static_mixer_settings_session
    # group
    completer_info = solver.settings.file.get_completer_info()
    assert {
        "batch_options",
        "beta_settings",
        "child_names",
        "get_active_child_names",
        "is_active",
        "python_name",
        "read_case",
    } < set([x[0] for x in completer_info])
    # command
    completer_info = solver.settings.file.read_case.get_completer_info()
    assert {"argument_names", "file_name", "is_active", "python_path"} < set(
        [x[0] for x in completer_info]
    )
    # parameter
    completer_info = solver.settings.file.read_case.file_name.get_completer_info()
    assert {"default_value", "is_active", "python_name", "set_state"} < set(
        [x[0] for x in completer_info]
    )
    # named-object
    completer_info = (
        solver.settings.setup.boundary_conditions.velocity_inlet.get_completer_info()
    )
    assert {
        "command_names",
        "get_object_names",
        "is_active",
        "list",
        "python_name",
    } < set([x[0] for x in completer_info])


@pytest.mark.fluent_version(">=25.2")
def test_concatenation_of_named_objects(mixing_elbow_case_data_session):
    solver = mixing_elbow_case_data_session

    assert list(solver.settings.setup.boundary_conditions.velocity_inlet) == [
        "hot-inlet",
        "cold-inlet",
    ]
    assert list(solver.settings.setup.boundary_conditions.wall) == [
        "wall-inlet",
        "wall-elbow",
    ]

    concatenated_named_objects = (
        solver.settings.setup.boundary_conditions.velocity_inlet
        + solver.settings.setup.boundary_conditions.wall
    )
    assert list(concatenated_named_objects) == [
        "hot-inlet",
        "cold-inlet",
        "wall-inlet",
        "wall-elbow",
    ]

    assert list(concatenated_named_objects()) == list(
        solver.settings.setup.boundary_conditions.velocity_inlet()
    ) + list(solver.settings.setup.boundary_conditions.wall())

    assert concatenated_named_objects.items() == list(
        solver.settings.setup.boundary_conditions.velocity_inlet.items()
    ) + list(solver.settings.setup.boundary_conditions.wall.items())

    with pytest.raises(TypeError):
        (
            solver.settings.setup.boundary_conditions.velocity_inlet
            + solver.settings.setup.boundary_conditions.wall["wall-inlet"]
        )

    chained_named_objects = (
        solver.settings.setup.boundary_conditions.velocity_inlet
        + solver.settings.setup.boundary_conditions.wall
        + solver.settings.setup.boundary_conditions.pressure_outlet
    )

    assert list(chained_named_objects) == [
        "hot-inlet",
        "cold-inlet",
        "wall-inlet",
        "wall-elbow",
        "outlet",
    ]

    assert (
        list(solver.settings.setup.boundary_conditions.pressure_outlet.items())[0]
        in chained_named_objects.items()
    )


def test_list_and_list_properties(new_solver_session):
    solver = new_solver_session
    if solver.get_fluent_version() < FluentVersion.v261:
        assert {"list_1", "list_properties_1"}.issubset(
            solver.settings.setup.materials.mixture.command_names
        )
    else:
        assert {"list", "list_properties"}.issubset(
            solver.settings.setup.materials.mixture.command_names
        )


@pytest.mark.fluent_version(">=26.1")
def test_get_active_command_names_in_named_objects(new_solver_session):
    solver = new_solver_session
    case_path = download_file("mixing_elbow.cas.h5", "pyfluent/mixing_elbow")
    download_file("mixing_elbow.dat.h5", "pyfluent/mixing_elbow")
    solver.file.read_case_data(file_name=case_path)
    active_command_names = (
        solver.settings.results.graphics.contour.get_active_command_names()
    )
    assert {"create", "delete", "make_a_copy", "display", "add_to_graphics"}.issubset(
        set(active_command_names)
    )
    all_command_names = solver.settings.results.graphics.contour.command_names
    assert {
        "create",
        "delete",
        "rename",
        "list",
        "list_properties",
        "make_a_copy",
        "display",
        "add_to_graphics",
    }.issubset(set(all_command_names))

    solver.settings.results.graphics.contour.create("c-1")
    active_command_names = (
        solver.settings.results.graphics.contour.get_active_command_names()
    )
    assert {
        "create",
        "delete",
        "rename",
        "list",
        "list_properties",
        "make_a_copy",
        "display",
        "add_to_graphics",
    }.issubset(set(active_command_names))
