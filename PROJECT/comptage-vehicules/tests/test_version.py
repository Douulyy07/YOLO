import re
from pathlib import Path

import comptage


def test_la_version_du_code_est_celle_de_pyproject():
    texte = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^version = "(.+)"', texte, re.M).group(1) == comptage.__version__
