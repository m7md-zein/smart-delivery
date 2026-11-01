import pytest

from config import Config
from src.agents.base import Agent
from src.environment import CityEnvironment


def make_env(**kw):
    return CityEnvironment(Config(**kw))


def test_city_size():
    env = make_env()
    assert len(env.blocks) == 24
    assert len(env.buildings) == 96
    assert all(len(ids) == 4 for ids in env.blocks.values())


def test_locations_on_unique_buildings():
    env = make_env()
    ids = [loc.building_id for loc in env.locations]
    assert len(ids) == len(set(ids)) == 21     # Depot + 20 عميل


def test_distance_is_symmetric():
    env = make_env()
    assert env.distance(0, 1) == pytest.approx(env.distance(1, 0))
    assert env.distance(3, 3) == 0
    assert env.distance(0, 1) > 0


def test_partial_observability():
    env = make_env()
    assert 0 < len(env.observe(0)) < env.graph.number_of_edges()


def test_traffic_stays_in_bounds():
    env = make_env()
    for t in range(1, 201):
        env.step(t)
    for _, _, d in env.graph.edges(data=True):
        assert 1.0 <= d["traffic"] <= env.cfg.traffic_max


def test_same_seed_same_city():
    a, b = make_env(), make_env()
    assert [l.building_id for l in a.locations] == [l.building_id for l in b.locations]


def test_agent_is_abstract():
    with pytest.raises(TypeError):
        Agent("x")