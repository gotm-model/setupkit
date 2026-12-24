# configurator

Components and add-ons configured from YAML, in three ways that give the same object:

| Way | Call |
|---|---|
| a dict of the constructor arguments | `Cls.from_yaml({"rate": 2.0})` (or `Cls(rate=2.0)`) |
| a YAML file of its own, of any name | `Cls.from_yaml("tpxo.yaml")` |
| a key of a shared file | `Cls.from_yaml(("setup.yaml", "water_age"))`, nested: `("setup.yaml", "components", "water_age")` |

A class gets this by deriving from `configurator.Configurable`; its constructor's keyword
arguments are the settings. Unknown keys are refused; `active: false` keeps a component's
file but leaves it out of the run (`yaml_active`); relative paths in the arguments listed
in `yaml_paths` are taken relative to the YAML file; `Cls.yaml_template()` writes the
file with every argument and its default.

```python
from configurator import Configurable

class Relaxation(Configurable):
    yaml_paths = ("file",)

    def __init__(self, rate: float = 1.0, file: str = "target.dat"):
        self.rate, self.file = rate, file

r = Relaxation.from_yaml(("setup.yaml", "relaxation"))
```

Used by GOTM (`gotm.Component`) and MBW (`mbw.Component`). Pure Python, PyYAML only: a
model can depend on it without GOTM's compiled code. Not specific to any model; it may
grow (e.g. a GUI for the settings).

```
pip install -e .
python -m pytest tests
```

Licence: EUPL-1.2 (LICENSE). © 2026 Bolding & Bruggeman ApS.
