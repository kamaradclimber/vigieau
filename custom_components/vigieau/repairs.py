"""Repair flows for Vigieau device-registry issues."""

import voluptuous as vol

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_registry import async_entries_for_device

from .const import DOMAIN
from .device_repairs import _OBSOLETE_DEVICE_IDENTIFIER


def _remove_orphaned_device(
    hass: HomeAssistant,
    issue_data: dict[str, str | int | float | None],
) -> bool:
    """Remove the device if it is still obsolete and has no entities."""
    device_id = issue_data.get("device_id")
    config_entry_id = issue_data.get("config_entry_id")
    device_registry = dr.async_get(hass)
    device = device_registry.async_get(device_id) if device_id else None

    if device is None:
        return True

    if (
        _OBSOLETE_DEVICE_IDENTIFIER not in device.identifiers
        or device.primary_config_entry != config_entry_id
    ):
        return True

    entity_registry = er.async_get(hass)
    entities = async_entries_for_device(
        entity_registry, device.id, include_disabled_entities=True
    )
    if entities:
        return False

    device_registry.async_remove_device(device.id)
    return True


class RemoveOrphanedDeviceFlow(RepairsFlow):
    """Confirm removal of an empty obsolete device."""

    async def async_step_init(
        self, user_input: dict[str, str] | None = None
    ) -> RepairsFlowResult:
        """Show confirmation and remove the device if it is still safe to do so."""
        issue_data = self.data or {}
        device_name = str(issue_data.get("device_name") or "Vigieau")

        if user_input is not None:
            # Re-check all conditions at fix time; the device may have changed
            # since the repair was first detected.
            if not _remove_orphaned_device(self.hass, issue_data):
                return self.async_abort(reason="device_not_empty")
            return self.async_create_entry(data={})

        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={"device_name": device_name},
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Create the fix flow for an orphaned device issue."""
    return RemoveOrphanedDeviceFlow()
