from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def db():
    from wizara import data

    if not (ROOT / "data" / data.NAME).exists():
        pytest.skip("the source file has not been downloaded")
    return data.connect(ROOT / "data")
