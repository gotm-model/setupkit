"""The three ways to configure (dict, own file, key of a shared file) give the same object."""

import io
import os

import pytest
import yaml

from configurator import Configurable, read_yaml, resolve_path, source_name, yaml_active


class Relax(Configurable):
    name = "relax"
    yaml_paths = ("file",)

    def __init__(self, rate: float = 1.0, depths=(0.0, 10.0), file: str = "target.dat", mode: str = "linear"):
        self.rate, self.depths, self.file, self.mode = rate, list(depths), file, mode

    def state(self):
        return (self.rate, self.depths, self.file, self.mode, self.active)


class Free(Configurable):
    def __init__(self, **kwargs):
        self.kwargs = kwargs


SETTINGS = {"rate": 2.5, "depths": [1.0, 5.0], "file": "/abs/target.dat", "mode": "exp"}


def test_three_ways_identical(tmp_path):
    own = tmp_path / "relax_own.yaml"
    own.write_text(yaml.safe_dump(SETTINGS))
    shared = tmp_path / "setup.yaml"
    shared.write_text(yaml.safe_dump({"title": "x", "relax": SETTINGS, "components": {"relax": SETTINGS}}))
    objs = [
        Relax(**SETTINGS),
        Relax.from_yaml(dict(SETTINGS)),
        Relax.from_yaml(str(own)),
        Relax.from_yaml(own),                                   # os.PathLike
        Relax.from_yaml((str(shared), "relax")),
        Relax.from_yaml((shared, "components", "relax")),       # nested key
        Relax.from_yaml(io.StringIO(yaml.safe_dump(SETTINGS))),  # open file
        Relax.from_yaml(yaml.safe_dump(SETTINGS)),              # YAML text
    ]
    assert all(o.state() == objs[0].state() for o in objs)


def test_defaults_from_empty_section(tmp_path):
    shared = tmp_path / "setup.yaml"
    shared.write_text("relax:\n")
    assert Relax.from_yaml((str(shared), "relax")).state() == Relax().state()
    assert Relax.from_yaml().state() == Relax().state()


def test_relative_paths_from_the_file(tmp_path):
    sub = tmp_path / "conf"
    sub.mkdir()
    (sub / "relax.yaml").write_text("file: data/t.dat\n")
    r = Relax.from_yaml(str(sub / "relax.yaml"))
    assert r.file == os.path.join(str(sub), "data", "t.dat")
    # a mapping has no file: the path stays as given
    assert Relax.from_yaml({"file": "data/t.dat"}).file == "data/t.dat"


def test_unknown_key_refused():
    with pytest.raises(TypeError, match="Unknown key.*bogus"):
        Relax.from_yaml({"bogus": 1})
    assert Free.from_yaml({"anything": 1}).kwargs == {"anything": 1}


def test_active(tmp_path):
    f = tmp_path / "relax.yaml"
    f.write_text("active: false\nrate: 3.0\n")
    assert not yaml_active(str(f))
    r = Relax.from_yaml(str(f))
    assert not r.active and r.rate == 3.0
    assert yaml_active({"rate": 1.0})
    assert yaml_active(str(tmp_path / "missing.yaml"))   # the component reports it
    with pytest.raises(TypeError, match="true or false"):
        Relax.from_yaml({"active": "no way"})


def test_missing_section_and_file(tmp_path):
    shared = tmp_path / "setup.yaml"
    shared.write_text("on: 1\n")
    with pytest.raises(KeyError, match="quote them"):
        read_yaml((str(shared), "on"))
    with pytest.raises(FileNotFoundError):
        read_yaml("no_such_file.yaml")
    with pytest.raises(TypeError):
        read_yaml((str(shared),))
    with pytest.raises(TypeError, match="must be a mapping"):
        Relax.from_yaml([1, 2])


def test_template_round_trip(tmp_path):
    text = Relax.yaml_template()
    assert text.startswith("# relax.yaml")
    f = tmp_path / "relax.yaml"
    f.write_text(text)
    r = Relax.from_yaml(str(f))
    assert (r.rate, r.depths, r.mode) == (1.0, [0.0, 10.0], "linear")


class Renamed(Relax):
    """A subclass that reads its mapping differently (as MBW's sluices and seepage)."""

    @classmethod
    def _from_mapping(cls, data, base):
        data = dict(data or {})
        if "speed" in data:
            data["rate"] = data.pop("speed")
        return super()._from_mapping(data, base)


def test_subclass_hook(tmp_path):
    f = tmp_path / "r.yaml"
    f.write_text("speed: 4.0\nfile: t.dat\n")
    for r in (Renamed.from_yaml(str(f)), Renamed.from_mapping({"speed": 4.0, "file": "t.dat"}, str(tmp_path))):
        assert r.rate == 4.0 and r.file == str(tmp_path / "t.dat")


def test_helpers():
    assert source_name(("a.yaml", "b", "c")) == "a.yaml: b: c"
    assert resolve_path(["x", "/y"], "/base") == ["/base/x", "/y"]

# SPDX-FileCopyrightText: 2026 Bolding & Bruggeman ApS
# SPDX-License-Identifier: EUPL-1.2
