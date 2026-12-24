"""configurator: components and add-ons configured from YAML, shared by GOTM and MBW.

A component (GOTM's :class:`gotm.Component`, MBW's ``mbw.Component``, an add-on's
Python class) is configured by its constructor arguments. :class:`Configurable` adds the
two other ways, so that every component can be configured in all three:

- from a **dict** (or any mapping) of its constructor arguments: ``Cls.from_yaml({...})``
  or simply ``Cls(**kwargs)``;
- from a **YAML file of its own**, of any name: ``Cls.from_yaml("tpxo.yaml")``;
- from a **key of a shared file**: ``Cls.from_yaml(("setup.yaml", "water_age"))``, or
  a nested one, ``("setup.yaml", "components", "water_age")``.

The three give the same object. Relative paths in the arguments named in
:attr:`Configurable.yaml_paths` are taken relative to the YAML file; unknown keys are
refused; ``active: false`` keeps a component's file but leaves it out of the run
(:func:`yaml_active`); :meth:`Configurable.yaml_template` writes the file with every
argument and its default.

Pure Python (PyYAML only), so that a model can depend on it without GOTM's compiled
code. Not specific to any model (it may grow, e.g. a GUI); kept in gotm-model, and MBW
takes it from here. It began as MBW's ``Component.from_yaml`` (2026-12-01).
"""

from __future__ import annotations

import inspect
import os
from typing import Any, Optional

__all__ = [
    "Configurable",
    "read_yaml",
    "yaml_active",
    "check_active",
    "source_name",
    "resolve_path",
    "constructor_parameters",
]

__version__ = "0.1.0"


def read_yaml(source: Any) -> tuple[Any, Optional[str]]:
    """Parsed YAML and the directory that relative paths in it refer to.

    ``source`` is one of:

    - a path (``str`` or :class:`os.PathLike`) of a YAML file;
    - an open file (anything with ``read()``; its ``name``, if it has one, gives the
      directory for relative paths);
    - YAML text (a string with a newline);
    - an already parsed mapping (or ``None``: all defaults);
    - a section of one of the above: a tuple ``(source, key, ...)``, e.g.
      ``("setup.yaml", "water_age")`` for the key ``water_age:`` of an existing file, or
      ``("setup.yaml", "components", "water_age")`` for a nested one. The section may be
      empty (all defaults) and must be a mapping otherwise.
    """
    if isinstance(source, tuple):
        if len(source) < 2 or not all(isinstance(k, str) for k in source[1:]):
            raise TypeError(f"A section of a YAML file is (file, key, ...), not {source!r}")
        data, base = read_yaml(source[0])
        where = source_name(source[0])
        for key in source[1:]:
            if not isinstance(data, dict) or key not in data:
                hint = ""
                if isinstance(data, dict) and any(isinstance(k, bool) for k in data):
                    hint = " (YAML reads the keys on, off, yes and no as true and false: quote them)"
                raise KeyError(f"No section {key!r} in {where}{hint}")
            data = data[key]
            where = f"{where}: {key}"
        return data, base
    if isinstance(source, (dict, list)) or source is None:
        return source, None
    if isinstance(source, os.PathLike) or (isinstance(source, str) and "\n" not in source
                                            and os.path.isfile(source)):
        import yaml

        with open(source) as f:
            return yaml.safe_load(f), os.path.dirname(os.path.abspath(source))
    if hasattr(source, "read"):
        import yaml

        name = getattr(source, "name", None)
        base = os.path.dirname(os.path.abspath(name)) if isinstance(name, (str, os.PathLike)) else None
        return yaml.safe_load(source), base
    if isinstance(source, str):
        import yaml

        data = yaml.safe_load(source)
        if isinstance(data, str):
            raise FileNotFoundError(f"No YAML file {source!r}")
        return data, None
    raise TypeError(f"Not a YAML configuration: {source!r}")


def check_active(value: Any, what: str) -> bool:
    """``value`` of ``active`` in the configuration of ``what``: true or false only."""
    if not isinstance(value, bool):
        raise TypeError(f"active in the YAML configuration of {what} must be true or false, not {value!r}")
    return value


def yaml_active(source: Any) -> bool:
    """False if the YAML configuration ``source`` (anything :func:`read_yaml` takes)
    says ``active: false``. Read before the component is created, so it also works for
    files in a model's own format (fabm.yaml, gotm.yaml): such a component is never
    created. A source that cannot be read counts as active: the component reports it."""
    try:
        data, _ = read_yaml(source)
    except (FileNotFoundError, TypeError, KeyError):
        return True
    if isinstance(data, dict) and "active" in data:
        return check_active(data["active"], source_name(source))
    return True


def source_name(source: Any) -> str:
    """A name of ``source`` for messages: the file, ``file: key: ...`` or ``YAML``."""
    if isinstance(source, tuple) and source:
        return ": ".join([source_name(source[0])] + [str(k) for k in source[1:]])
    if isinstance(source, os.PathLike) or (isinstance(source, str) and "\n" not in source):
        return os.fspath(source)
    name = getattr(source, "name", None)
    if hasattr(source, "read") and isinstance(name, (str, os.PathLike)):
        return os.fspath(name)
    return "YAML"


def constructor_parameters(cls) -> Optional[list]:
    """The keyword arguments of the constructor of ``cls`` (None if it takes ``**kwargs``)."""
    params = inspect.signature(cls.__init__).parameters.values()
    if any(p.kind is p.VAR_KEYWORD for p in params):
        return None
    return [p.name for p in params if p.name != "self" and p.kind is not p.VAR_POSITIONAL]


def resolve_path(value: Any, base: str) -> Any:
    """``value`` (a path or a list of paths) relative to the directory ``base``;
    ``~`` expanded, absolute paths kept."""
    if isinstance(value, str):
        value = os.path.expanduser(value)
        return value if os.path.isabs(value) else os.path.normpath(os.path.join(base, value))
    if isinstance(value, list):
        return [resolve_path(v, base) for v in value]
    return value


class Configurable:
    """Mix-in: a class configured by its constructor arguments, also from YAML.

    A subclass needs nothing more than a constructor with keyword arguments. It may set
    :attr:`yaml_paths` and override :meth:`from_yaml` when its YAML file means something
    else (FABM's fabm.yaml)."""

    #: Constructor arguments that are paths: in a YAML configuration (:meth:`from_yaml`)
    #: relative paths are taken relative to the YAML file.
    yaml_paths: tuple = ()

    #: False: the component is left out of the run. Set from ``active: false`` in its
    #: YAML configuration, so a setup can keep a component (and its file) without using it.
    active: bool = True

    @classmethod
    def from_yaml(cls, source: Any = None):
        """Create the object from a YAML file of its own (any name), from a key of a
        shared file, ``(file, key, ...)``, or from a mapping of its constructor
        arguments (see :func:`read_yaml` for all forms of ``source``; None: all
        defaults)."""
        data, base = read_yaml(source)
        return cls._from_mapping(data, base)

    @classmethod
    def from_mapping(cls, data: Any, base: Optional[str] = None):
        """Create the object from a mapping of its constructor arguments (plus
        ``active``); relative paths of :attr:`yaml_paths` are taken relative to ``base``."""
        return cls._from_mapping(data, base)

    @classmethod
    def _from_mapping(cls, data: Any, base: Optional[str]):
        """The one place a mapping becomes the object: a subclass that reads its
        mapping differently overrides this and calls ``super()._from_mapping``."""
        data = {} if data is None else data
        if not isinstance(data, dict):
            raise TypeError(f"The YAML configuration of {cls.__name__} must be a mapping, not {data!r}")
        data = dict(data)
        active = check_active(data.pop("active", True), cls.__name__)
        params = constructor_parameters(cls)
        if params is not None:
            unknown = sorted(set(data) - set(params))
            if unknown:
                raise TypeError(
                    f"Unknown key(s) in the YAML configuration of {cls.__name__}: "
                    f"{', '.join(unknown)}. Known: {', '.join(params)}"
                )
        kwargs = dict(data)
        for key in cls.yaml_paths:
            if base is not None and key in kwargs:
                kwargs[key] = resolve_path(kwargs[key], base)
        obj = cls(**kwargs)
        if not active:
            obj.active = False
        return obj

    @classmethod
    def yaml_template(cls) -> str:
        """The YAML file with every constructor argument and its default (a starting
        point for :meth:`from_yaml`; arguments without a default are marked
        ``# required``)."""
        import yaml

        name = getattr(cls, "name", "") or cls.__name__.lower()
        lines = [f"# {name}.yaml",
                 "active: true   # false: left out of the run (the file is kept)"]
        for p in inspect.signature(cls.__init__).parameters.values():
            if p.name == "self" or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
                continue
            if p.default is inspect.Parameter.empty:
                lines.append(f"{p.name}:   # required")
                continue
            default = list(p.default) if isinstance(p.default, tuple) else p.default
            try:
                value = yaml.safe_dump(default, default_flow_style=True, width=1000).strip()
                value = value.removesuffix("\n...").strip()
            except yaml.representer.RepresenterError:
                value = f"  # default: {p.default!r}"
            lines.append(f"{p.name}: {value}")
        return "\n".join(lines) + "\n"

# SPDX-FileCopyrightText: 2026 Bolding & Bruggeman ApS
# SPDX-License-Identifier: EUPL-1.2
