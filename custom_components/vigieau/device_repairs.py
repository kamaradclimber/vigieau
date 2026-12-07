"""Repairs for obsolete Vigieau device-registry entries."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.entity_registry import async_entries_for_device

from .const import CONF_INSEE_CODE, DEVICE_ID_KEY, DOMAIN, NAME

_OBSOLETE_DEVICE_IDENTIFIER = (DOMAIN, "None")


def _orphaned_device_issue_id(config_entry_id: str, device_id: str) -> str:
    return f"orphaned_device_{config_entry_id}_{device_id}"


@callback
def async_check_orphaned_devices(
    hass: HomeAssistant, config_entry: ConfigEntry
) -> None:
    """Report empty legacy devices created with a missing device identifier."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    devices = dr.async_entries_for_config_entry(
        device_registry, config_entry.entry_id
    )

    expected_identifier = config_entry.data.get(DEVICE_ID_KEY)
    if expected_identifier is None:
        expected_identifier = config_entry.data.get(CONF_INSEE_CODE)

    has_current_device = expected_identifier is not None and any(
        (DOMAIN, str(expected_identifier)) in device.identifiers
        for device in devices
    )

    for device in devices:
        if _OBSOLETE_DEVICE_IDENTIFIER not in device.identifiers:
            continue

        issue_id = _orphaned_device_issue_id(config_entry.entry_id, device.id)
        entities = async_entries_for_device(
            entity_registry, device.id, include_disabled_entities=True
        )
        if has_current_device and not entities:
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                data={
                    "config_entry_id": config_entry.entry_id,
                    "device_id": device.id,
                    "device_name": device.name or NAME,
                },
                is_fixable=True,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="orphaned_device",
                translation_placeholders={"device_name": device.name or NAME},
            )
        else:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
