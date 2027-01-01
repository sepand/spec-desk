import tomllib
from pathlib import Path

import spec_desk


def test_version_matches_the_project_file():
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
    assert spec_desk.__version__ == project["project"]["version"]
