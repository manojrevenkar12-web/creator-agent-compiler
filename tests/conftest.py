import pytest
import yaml

from cac.paths import CONFIG


@pytest.fixture(scope="session")
def cfg():
    return yaml.safe_load((CONFIG / "lab.yml").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def fitness(cfg):
    from cac.compiler.compile import compile_campaign
    from cac.spec import load
    return compile_campaign(load("fitness-coach"), cfg)
