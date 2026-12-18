import pytest

from othernine import ValueMap
from othernine.demo import demo_match


@pytest.fixture(scope="session")
def value_map():
    return ValueMap.load()


@pytest.fixture(scope="session")
def match():
    return demo_match(minutes=14)
