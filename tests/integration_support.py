"""Lightweight Home Assistant stubs for stdlib-only integration tests."""

from __future__ import annotations

import copy
import importlib.util
import sys
import types
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

COMPONENT_DIR = (
    Path(__file__).resolve().parents[1] / "custom_components" / "menstruation"
)
PACKAGE = "menstruation_under_test"


class HomeAssistantError(Exception):
    """Minimal HomeAssistantError stub."""

    def __init__(
        self,
        *args: object,
        translation_domain: str | None = None,
        translation_key: str | None = None,
        translation_placeholders: dict[str, str] | None = None,
    ) -> None:
        super().__init__(*args)
        self.translation_domain = translation_domain
        self.translation_key = translation_key
        self.translation_placeholders = translation_placeholders


class ServiceValidationError(HomeAssistantError):
    """Minimal ServiceValidationError stub."""


class _GenericStub:
    """Allow ConfigEntry[Runtime] style annotations."""

    def __class_getitem__(cls, item: Any) -> type:
        return cls


class ConfigEntry(_GenericStub):
    """Minimal ConfigEntry stub."""


class HomeAssistant(_GenericStub):
    """Minimal HomeAssistant stub."""


class Entity:
    """Minimal entity with state-write tracking."""

    def async_write_ha_state(self) -> None:
        self.state_write_count = getattr(self, "state_write_count", 0) + 1

    def async_on_remove(self, func: Any) -> None:
        self._on_remove = func


class CalendarEntity(Entity):
    """Minimal CalendarEntity stub."""

    def async_update_event_listeners(self) -> None:
        self.event_listener_updates = getattr(self, "event_listener_updates", 0) + 1


@dataclass
class CalendarEvent:
    """Minimal CalendarEvent stub."""

    start: date | datetime
    end: date | datetime
    summary: str
    description: str | None = None


class DeviceInfo(dict):
    """Minimal DeviceInfo stub."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)


class UnitOfTime:
    """Minimal UnitOfTime stub."""

    DAYS = "d"


class SensorDeviceClass:
    """Minimal SensorDeviceClass stub."""

    DATE = "date"


@dataclass(frozen=True, kw_only=True)
class SensorEntityDescription:
    """Minimal SensorEntityDescription stub."""

    key: str
    translation_key: str | None = None
    device_class: Any = None
    native_unit_of_measurement: Any = None
    icon: str | None = None


class SensorEntity(Entity):
    """Minimal SensorEntity stub."""


class FakeStore:
    """In-memory Store replacement shared by runtime and cleanup tests."""

    data_by_key: dict[str, Any] = {}
    removed_keys: list[str] = []
    instances: list["FakeStore"] = []

    def __init__(self, hass: Any, version: int, key: str) -> None:
        self.hass = hass
        self.version = version
        self.key = key
        self.saved: list[Any] = []
        self.instances.append(self)

    async def async_load(self) -> Any:
        return copy.deepcopy(self.data_by_key.get(self.key))

    async def async_save(self, data: Any) -> None:
        snapshot = copy.deepcopy(data)
        self.saved.append(snapshot)
        self.data_by_key[self.key] = snapshot

    async def async_remove(self) -> None:
        self.data_by_key.pop(self.key, None)
        self.removed_keys.append(self.key)

    @classmethod
    def reset(cls) -> None:
        cls.data_by_key.clear()
        cls.removed_keys.clear()
        cls.instances.clear()


def _module(name: str) -> types.ModuleType:
    module = types.ModuleType(name)
    module.__path__ = []
    sys.modules[name] = module
    return module


def install_ha_stubs() -> None:
    """Install Home Assistant stubs once for the current test process."""
    existing = sys.modules.get("homeassistant")
    if existing is not None and getattr(existing, "_menstruation_test_stub", False):
        return

    ha = _module("homeassistant")
    ha._menstruation_test_stub = True

    core = _module("homeassistant.core")
    core.HomeAssistant = HomeAssistant
    core.callback = lambda func: func

    config_entries = _module("homeassistant.config_entries")
    config_entries.ConfigEntry = ConfigEntry

    exceptions = _module("homeassistant.exceptions")
    exceptions.HomeAssistantError = HomeAssistantError
    exceptions.ServiceValidationError = ServiceValidationError

    const = _module("homeassistant.const")
    const.UnitOfTime = UnitOfTime

    _module("homeassistant.helpers")
    device_registry = _module("homeassistant.helpers.device_registry")
    device_registry.DeviceInfo = DeviceInfo

    dispatcher = _module("homeassistant.helpers.dispatcher")

    def async_dispatcher_send(hass: Any, signal: str) -> None:
        signals = getattr(hass, "dispatched_signals", None)
        if signals is not None:
            signals.append(signal)

    def async_dispatcher_connect(
        hass: Any, signal: str, target: Any
    ) -> Any:
        return lambda: None

    dispatcher.async_dispatcher_send = async_dispatcher_send
    dispatcher.async_dispatcher_connect = async_dispatcher_connect

    entity = _module("homeassistant.helpers.entity")
    entity.Entity = Entity

    entity_platform = _module("homeassistant.helpers.entity_platform")
    entity_platform.AddEntitiesCallback = Any

    storage = _module("homeassistant.helpers.storage")
    storage.Store = FakeStore

    _module("homeassistant.components")
    calendar_component = _module("homeassistant.components.calendar")
    calendar_component.CalendarEntity = CalendarEntity
    calendar_component.CalendarEvent = CalendarEvent

    sensor_component = _module("homeassistant.components.sensor")
    sensor_component.SensorDeviceClass = SensorDeviceClass
    sensor_component.SensorEntity = SensorEntity
    sensor_component.SensorEntityDescription = SensorEntityDescription

    _module("homeassistant.util")
    dt_util = _module("homeassistant.util.dt")
    dt_util.current_datetime = datetime(2026, 8, 15, 12, 0)
    dt_util.now = lambda: dt_util.current_datetime


def set_today(value: date) -> None:
    """Set the date returned by the stubbed dt_util.now()."""
    install_ha_stubs()
    sys.modules["homeassistant.util.dt"].current_datetime = datetime(
        value.year, value.month, value.day, 12, 0
    )


def load_component_module(name: str) -> types.ModuleType:
    """Load one integration module under a fake package without importing __init__."""
    install_ha_stubs()
    package = sys.modules.get(PACKAGE)
    if package is None:
        package = types.ModuleType(PACKAGE)
        package.__path__ = [str(COMPONENT_DIR)]
        package.__package__ = PACKAGE
        sys.modules[PACKAGE] = package

    full_name = f"{PACKAGE}.{name}"
    if full_name in sys.modules:
        return sys.modules[full_name]

    path = COMPONENT_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(full_name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[full_name] = module
    spec.loader.exec_module(module)
    return module
