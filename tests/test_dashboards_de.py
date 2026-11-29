"""The German sample dashboards are generated from the English ones."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from homeassistant.util import slugify as ha_slugify

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "make_dashboards_de", ROOT / "tools" / "make_dashboards_de.py"
)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


def test_german_dashboards_are_up_to_date() -> None:
    """Run ``python tools/make_dashboards_de.py`` after a dashboard change."""
    for path, content in tool.build().items():
        assert path.exists(), f"{path.name} is missing"
        assert path.read_text(encoding="utf-8") == content, f"{path.name} is outdated"


def test_slugify_matches_home_assistant() -> None:
    for language in ("en", "de"):
        data = json.loads(
            (tool.TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8")
        )
        for entities in data["entity"].values():
            for entity in entities.values():
                name = entity["name"]
                assert tool.slugify(name) == ha_slugify(name), name


def test_known_german_entity_id() -> None:
    translator = tool.Translator()

    assert (
        translator.translate("button", "connect_selected_network")
        == "ausgewahltes_wlan_verbinden"
    )
    assert (
        translator.translate("sensor", "data_limit_used_sim_1")
        == "datenlimit_genutzt_sim_1"
    )
