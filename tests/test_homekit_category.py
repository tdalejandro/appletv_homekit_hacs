"""Tests for the Apple TV HomeKit category wrapper (Home Assistant stubbed)."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

INTEGRATION = (
    Path(__file__).parents[1] / "custom_components" / "appletv_homekit_hacs"
)
DOMAIN = "appletv_homekit_hacs"


class FakeTelevision:
    """Stand-in for Home Assistant's TelevisionMediaPlayer."""

    def __init__(self, hass, driver, name, entity_id, aid, config):
        self.hass = hass
        self.entity_id = entity_id
        self.category = 31


class FakeEntry:
    def __init__(self, platform):
        self.platform = platform


class FakeRegistry:
    def __init__(self, platforms):
        self._platforms = platforms

    def async_get(self, entity_id):
        platform = self._platforms.get(entity_id)
        return None if platform is None else FakeEntry(platform)


class _AnyAttr:
    """Platform stand-in: every attribute is its own name."""

    def __getattr__(self, name):
        return name


def _module(name, **attrs):
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    return module


class CategoryTests(unittest.TestCase):
    """Verify which entities get the Apple TV category and that it is undone."""

    def setUp(self) -> None:
        self.types = {"TelevisionMediaPlayer": FakeTelevision, "Other": object}
        registry = FakeRegistry(
            {
                "media_player.sala_homekit_tv": DOMAIN,
                "media_player.tv_samsung": "samsungtv_smart",
            }
        )
        er = _module("homeassistant.helpers.entity_registry")
        er.async_get = lambda hass: registry
        helpers = _module("homeassistant.helpers", entity_registry=er)
        stubs = {
            "homeassistant": _module("homeassistant"),
            "homeassistant.const": _module(
                "homeassistant.const", Platform=_AnyAttr()
            ),
            "homeassistant.helpers": helpers,
            "homeassistant.helpers.entity_registry": er,
            "homeassistant.components": _module("homeassistant.components"),
            "homeassistant.components.homekit": _module(
                "homeassistant.components.homekit"
            ),
            "homeassistant.components.homekit.accessories": _module(
                "homeassistant.components.homekit.accessories", TYPES=self.types
            ),
        }
        package = _module("atv_pkg")
        package.__path__ = [str(INTEGRATION)]
        stubs["atv_pkg"] = package
        patcher = mock.patch.dict(sys.modules, stubs)
        patcher.start()
        self.addCleanup(patcher.stop)

        for sub in ("const", "homekit_category"):
            spec = importlib.util.spec_from_file_location(
                f"atv_pkg.{sub}", INTEGRATION / f"{sub}.py"
            )
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            sys.modules[f"atv_pkg.{sub}"] = module
            spec.loader.exec_module(module)
        self.mod = sys.modules["atv_pkg.homekit_category"]

    def _build(self, entity_id):
        return self.types["TelevisionMediaPlayer"](
            object(), object(), "name", entity_id, 1, {}
        )

    def test_proxy_gets_apple_tv_category(self) -> None:
        self.assertTrue(self.mod.async_install())
        self.assertEqual(self._build("media_player.sala_homekit_tv").category, 24)

    def test_other_tvs_keep_television_category(self) -> None:
        self.mod.async_install()
        self.assertEqual(self._build("media_player.tv_samsung").category, 31)
        self.assertEqual(self._build("media_player.unknown").category, 31)

    def test_wrapper_keeps_base_class(self) -> None:
        self.mod.async_install()
        self.assertTrue(
            issubclass(self.types["TelevisionMediaPlayer"], FakeTelevision)
        )

    def test_uninstall_restores_original_on_last_user(self) -> None:
        self.mod.async_install()
        self.mod.async_install()
        self.mod.async_uninstall()
        self.assertIsNot(self.types["TelevisionMediaPlayer"], FakeTelevision)
        self.mod.async_uninstall()
        self.assertIs(self.types["TelevisionMediaPlayer"], FakeTelevision)

    def test_extra_uninstall_is_harmless(self) -> None:
        self.mod.async_uninstall()
        self.assertIs(self.types["TelevisionMediaPlayer"], FakeTelevision)

    def test_missing_type_is_not_installed(self) -> None:
        del self.types["TelevisionMediaPlayer"]
        self.assertFalse(self.mod.async_install())
        self.assertNotIn("TelevisionMediaPlayer", self.types)

    def test_registry_failure_does_not_break_creation(self) -> None:
        self.mod.async_install()
        with mock.patch.object(self.mod, "_is_proxy_entity", side_effect=KeyError):
            accessory = self._build("media_player.sala_homekit_tv")
        self.assertEqual(accessory.category, 31)


if __name__ == "__main__":
    unittest.main()
