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

from os.path import dirname, join
from pathlib import Path
import shutil

import defusedxml.ElementTree as ET
import pytest

from ansys.fluent.core import examples
from ansys.fluent.core.offline import _lispy
from ansys.fluent.core.offline._pre_processor import remove_unsupported_xml_chars
from ansys.fluent.core.offline.case_file import (
    CaseFile,
    InputParameter,
    InputParameterOld,
    MeshType,
    _get_case_file_name_from_flprj,
    _get_processed_string,
)


def call_casereader(
    case_file_name: str | None = None,
    project_file_name: str | None = None,
    expected: dict | None = None,
):
    reader = CaseFile(
        case_file_name=case_file_name, project_file_name=project_file_name
    )
    if expected is not None:
        assert reader.precision() == expected["precision"]
        assert reader.num_dimensions() == expected["num_dimensions"]
        assert reader.iter_count() == expected["iter_count"]
        assert {
            p.name: (p.numeric_value, p.units) for p in reader.input_parameters()
        } == expected["input_parameters"]
        assert {p.name: p.units for p in reader.output_parameters()} == expected[
            "output_parameters"
        ]


def call_casereader_static_mixer(
    case_file_name: str | None = None, project_file_name: str | None = None
):
    call_casereader(
        case_file_name=case_file_name,
        project_file_name=project_file_name,
        expected=dict(
            precision=2,
            num_dimensions=3,
            iter_count=100,
            input_parameters=dict(
                inlet1_temp=(300, "K"),
                inlet1_vel=(1, "m/s"),
                inlet2_temp=(350, "K"),
                inlet2_vel=(1, "m/s"),
            ),
            output_parameters={
                "outlet-temp-avg-op": "K",
                "outlet-vel-avg-op": "m s^-1",
            },
        ),
    )


def static_mixer_file():
    return examples.download_file(
        "Static_Mixer_Parameters.cas.h5",
        "pyfluent/static_mixer",
        return_without_path=False,
    )


def test_casereader_static_mixer_h5():
    call_casereader_static_mixer(case_file_name=static_mixer_file())


def test_casereader_static_mixer_binary_cas():
    call_casereader_static_mixer(
        case_file_name=examples.download_file(
            "Static_Mixer_Parameters_legacy_binary.cas",
            "pyfluent/static_mixer",
            return_without_path=False,
        )
    )


def test_casereader_static_mixer_binary_gz():
    call_casereader_static_mixer(
        case_file_name=examples.download_file(
            "Static_Mixer_Parameters_legacy_binary.cas.gz",
            "pyfluent/static_mixer",
            return_without_path=False,
        )
    )


def test_casereader_static_mixer_text_cas():
    call_casereader_static_mixer(
        case_file_name=examples.download_file(
            "Static_Mixer_Parameters_legacy_text.cas",
            "pyfluent/static_mixer",
            return_without_path=False,
        )
    )


def test_casereader_static_mixer_text_gz():
    call_casereader_static_mixer(
        case_file_name=examples.download_file(
            "Static_Mixer_Parameters_legacy_text.cas.gz",
            "pyfluent/static_mixer",
            return_without_path=False,
        )
    )


def create_dir_structure_locally(copy_1: bool = False, copy_2: bool = False):
    # Copying from and then creating the entire directory structure locally
    case_file_dir = (
        "Static_Mixer_Parameter_project_file/"
        "Static_Mixer_Parameters.cffdb/Static_Mixer_Parameters-Solve"
    )
    case_file_name = examples.download_file(
        "Static_Mixer_Parameters.cas.h5",
        "pyfluent/static_mixer/" + case_file_dir,
        return_without_path=False,
    )
    prj_dir = join(dirname(case_file_name), case_file_dir)
    Path(prj_dir).mkdir(parents=True, exist_ok=True)
    if copy_1:
        shutil.copy2(case_file_name, prj_dir)
    if copy_2:
        case_file_name_2 = examples.download_file(
            "Static_Mixer_Parameters_legacy_binary.cas.gz",
            "pyfluent/static_mixer",
            return_without_path=False,
        )
        shutil.copy2(case_file_name_2, prj_dir)
    prj_file_dir = "Static_Mixer_Parameter_project_file"
    prj_file = r"Static_Mixer_Parameters.flprj"
    prj_file_name = examples.download_file(
        prj_file, "pyfluent/static_mixer/" + prj_file_dir, return_without_path=False
    )
    prj_file_dir = join(dirname(prj_file_name), prj_file_dir)
    shutil.copy2(prj_file_name, prj_file_dir)

    return join(prj_file_dir, prj_file)


def test_processed_string():
    assert (
        _get_processed_string(b"Hello! World (37 ( Get this part of the string ))")
        == "(37 ( Get this part of the string ))"
    )


@pytest.mark.parametrize("normal_folder", ["populated", "empty", "missing"])
@pytest.mark.filterwarnings("error::DeprecationWarning")
def test_project_case_file_folder_lookup(tmp_path, normal_folder):
    def folder(name, case_file):
        return (
            f'<{name}><Input><Case><Target value="{case_file}"/>'
            f"</Case></Input></{name}>"
        )

    normal = {
        "populated": folder("simulation", "normal.cas.h5"),
        "empty": "<simulation/>",
        "missing": "",
    }[normal_folder]
    project = tmp_path / "test.flprj"
    project.write_text(
        '<Project><Metadata><CurrentSimulation value="12345simulation!"/>'
        f'</Metadata>{normal}{folder("_simulation", "fallback.cas.h5")}</Project>',
        encoding="utf-8",
    )
    expected = "normal.cas.h5" if normal_folder == "populated" else "fallback.cas.h5"
    assert _get_case_file_name_from_flprj(project) == expected


def test_casereader_no_file():
    with pytest.raises(FileNotFoundError):
        call_casereader("no_file.cas.h5")


def test_casereader_with_both_project_and_case_file():
    with pytest.raises(RuntimeError):
        call_casereader(
            case_file_name="case_file.cas.h5", project_file_name="project.flprj"
        )


def test_casereader_for_project_directory_invalid_project_file():
    with pytest.raises(FileNotFoundError):
        call_casereader(project_file_name="project.flprx")


def test_case_reader_with_bad_data_to_be_skipped_and_input_parameters_labeled_differently():
    call_casereader(
        case_file_name=examples.download_file(
            "mixer-ran_2019r3.cas.gz", "pyfluent/optislang", return_without_path=False
        ),
        expected=dict(
            precision=1,
            num_dimensions=3,
            iter_count=25,
            input_parameters=dict(
                swirl_max_hot=(0.1, "m s^-1"),
                vel_hot=(0.1, "m s^-1"),
                vel_cold=(0.1, "m s^-1"),
                swirl_max_cold=(0.1, "m s^-1"),
            ),
            output_parameters={
                "p2-op": "kg m^-1 s^-2",
                "t-dev-op": "K",
                "p1-op": "kg m^-1 s^-2",
                "ave_temp_out": "K",
            },
        ),
    )


def test_case_reader_get_rp_and_config_vars():
    reader = CaseFile(case_file_name=static_mixer_file())
    rp_vars = reader.rp_vars()
    assert rp_vars
    assert hasattr(rp_vars, "__getitem__")
    config_vars = reader.config_vars()
    assert config_vars
    assert hasattr(config_vars, "__getitem__")
    assert config_vars["rp-3d?"] is True
    assert reader.config_var("rp-3d?") is True
    assert reader.config_var.rp_3d__q() is True
    assert reader.rp_var.smooth_mesh.niter() == 4
    assert reader.rp_var.pressure.output_dpdt__q() is True
    assert len(reader.rp_var.context.map_r17__plus()) == 53
    assert reader.rp_var.defaults.pre_r19__dot0_early__q() is False

    with pytest.raises(RuntimeError) as msg:
        reader.rp_var.defaults.pre_r19__dot0_early()

    with pytest.raises(ValueError) as msg:
        reader.config_var("rp-3d")
    assert (
        msg.value.args[0] == "'config-vars' has no attribute 'rp-3d'.\n"
        "The most similar names are: rp-3d?, rp-des?"
    )


def test_case_reader_input_parameter():
    number = InputParameter(raw_data=(("name", "n"), ("definition", "12.4")))

    assert number.name == "n"
    assert number.units == ""
    assert number.numeric_value == 12.4
    assert number.value == "12.4"

    length = InputParameter(raw_data=(("name", "x"), ("definition", "12.4 [m]")))

    assert length.name == "x"
    assert length.units == "m"
    assert length.numeric_value == 12.4
    assert length.value == "12.4 [m]"

    momentum = InputParameter(
        raw_data=(("name", "p"), ("definition", "12.4 [kg m s^-1]"))
    )

    assert momentum.name == "p"
    assert momentum.units == "kg m s^-1"
    assert momentum.numeric_value == 12.4
    assert momentum.value == "12.4 [kg m s^-1]"

    velocity = InputParameter(raw_data=(("name", "v"), ("definition", "2[m/s]")))

    assert velocity.name == "v"
    assert velocity.units == "m/s"
    assert velocity.numeric_value == 2
    assert velocity.value == "2 [m/s]"

    vel_data = [
        "real-1",
        [
            ("type", "real"),
            ["name", ("value", '"inlet_velocity"'), ("type", "string-class")],
            [
                "parameter-value",
                ("type", "real-class"),
                ("value", 20.0),
                ("min", False),
                ("max", False),
                ("units-quantity", "velocity"),
            ],
        ],
    ]
    velocity = InputParameterOld(raw_data=vel_data)

    assert velocity.name == "inlet_velocity"
    assert velocity.value == [
        "parameter-value",
        ("type", "real-class"),
        ("value", 20.0),
        ("min", False),
        ("max", False),
        ("units-quantity", "velocity"),
    ]
    assert velocity.units == "velocity"
    assert velocity.numeric_value == 20.0


def test_lispy_for_multiline_string():
    assert _lispy.parse('(define x "abc\ndef")') == ["define", "x", '"abc\ndef"']


def test_lispy_for_quotes():
    assert _lispy.parse(
        '(define x "\n(format \\"\n-------------------------\nRunning Original Settings\n------------------------\n\\")")'
    ) == [
        "define",
        "x",
        '"\n(format \\"\n-------------------------\nRunning Original Settings\n------------------------\n\\")"',
    ]


def test_mesh_reader():
    mesh_file_2d = examples.download_file(
        "sample_2d_mesh.msh.h5",
        "pyfluent/surface_mesh",
        return_without_path=False,
    )
    mesh_file_3d = examples.download_file(
        "mixing_elbow.msh.h5",
        "pyfluent/mixing_elbow",
        return_without_path=False,
    )
    case_file = examples.download_file(
        "mixing_elbow.cas.h5",
        "pyfluent/mixing_elbow",
        return_without_path=False,
    )
    mesh_reader_2d = CaseFile(case_file_name=mesh_file_2d)
    mesh_reader_3d = CaseFile(case_file_name=mesh_file_3d)
    case_reader = CaseFile(case_file_name=case_file)

    assert mesh_reader_2d.get_mesh().get_mesh_type() == MeshType.SURFACE
    assert mesh_reader_3d.get_mesh().get_mesh_type() == MeshType.VOLUME
    assert case_reader.get_mesh().get_mesh_type() == MeshType.VOLUME

    assert mesh_reader_2d.precision() is None
    assert mesh_reader_3d.precision() is None
    assert case_reader.precision() == 2


def test_preprocessor():
    content = """
    <Project type="object" class="PFolder">
    <Metadata type="object" class="ansys::Project::MetadataHoof">
        <ProjectStoragePolicy::FolderEnabled class="string" value="true"/>
    </Metadata>
    </Project>
    """
    expected = """
    <Project type="object" class="PFolder">
    <Metadata type="object" class="ansys::Project::MetadataHoof">
        <ProjectStoragePolicy__FolderEnabled class="string" value="true"/>
    </Metadata>
    </Project>
    """
    with pytest.raises(ET.ParseError):
        ET.fromstring(content)
    pre_processed = remove_unsupported_xml_chars(content)
    assert pre_processed == expected
    assert ET.fromstring(pre_processed)


def test_read_flprj_3891():
    # Read the .flprj file from https://github.com/ansys/pyfluent/issues/3891
    data_zip = examples.download_file(
        "data.zip",
        "pyfluent/flprj_3891",
        return_without_path=False,
    )
    prj_file_name = next(Path(data_zip).with_suffix("").glob("*.flprj"))
    assert (
        CaseFile(project_file_name=prj_file_name).get_mesh().get_mesh_type()
        == MeshType.VOLUME
    )
