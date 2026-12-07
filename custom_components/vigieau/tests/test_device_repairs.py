import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from custom_components.vigieau.const import DEVICE_ID_KEY, DOMAIN
from custom_components.vigieau.device_repairs import (
    _orphaned_device_issue_id,
    async_check_orphaned_devices,
)
from custom_components.vigieau.repairs import _remove_orphaned_device


class TestOrphanedDeviceDetection(unittest.TestCase):
    def setUp(self):
        self.hass = MagicMock()
        self.config_entry = SimpleNamespace(
            entry_id="entry-1", data={DEVICE_ID_KEY: "12345"}
        )
        self.current_device = SimpleNamespace(
            id="current-device", identifiers={(DOMAIN, "12345")}
        )
        self.orphaned_device = SimpleNamespace(
            id="orphaned-device",
            name="Vigieau Example",
            identifiers={(DOMAIN, "None")},
        )
        self.device_registry = MagicMock()
        self.entity_registry = MagicMock()

    def _run_detection(self, devices, entities=()):
        with (
            patch(
                "custom_components.vigieau.device_repairs.dr.async_get",
                return_value=self.device_registry,
            ),
            patch(
                "custom_components.vigieau.device_repairs.er.async_get",
                return_value=self.entity_registry,
            ),
            patch(
                "custom_components.vigieau.device_repairs.dr.async_entries_for_config_entry",
                return_value=devices,
            ),
            patch(
                "custom_components.vigieau.device_repairs.async_entries_for_device",
                return_value=list(entities),
            ),
            patch(
                "custom_components.vigieau.device_repairs.ir.async_create_issue"
            ) as create_issue,
            patch(
                "custom_components.vigieau.device_repairs.ir.async_delete_issue"
            ) as delete_issue,
        ):
            async_check_orphaned_devices(self.hass, self.config_entry)
        return create_issue, delete_issue

    def test_creates_repair_for_empty_duplicate_device(self):
        create_issue, delete_issue = self._run_detection(
            [self.current_device, self.orphaned_device]
        )

        create_issue.assert_called_once()
        self.assertEqual(
            create_issue.call_args.args[:3],
            (
                self.hass,
                DOMAIN,
                _orphaned_device_issue_id("entry-1", "orphaned-device"),
            ),
        )
        self.assertTrue(create_issue.call_args.kwargs["is_fixable"])
        self.assertEqual(
            create_issue.call_args.kwargs["data"]["device_id"],
            "orphaned-device",
        )
        delete_issue.assert_not_called()

    def test_does_not_offer_removal_while_device_has_entities(self):
        create_issue, delete_issue = self._run_detection(
            [self.current_device, self.orphaned_device], entities=[object()]
        )

        create_issue.assert_not_called()
        delete_issue.assert_called_once_with(
            self.hass,
            DOMAIN,
            _orphaned_device_issue_id("entry-1", "orphaned-device"),
        )

    def test_does_not_report_orphan_without_valid_device(self):
        create_issue, _ = self._run_detection([self.orphaned_device])

        create_issue.assert_not_called()


class TestOrphanedDeviceRemoval(unittest.TestCase):
    def test_removes_only_empty_legacy_device(self):
        device = SimpleNamespace(
            id="orphaned-device",
            identifiers={(DOMAIN, "None")},
            primary_config_entry="entry-1",
        )
        device_registry = MagicMock()
        device_registry.async_get.return_value = device
        issue_data = {
            "device_id": device.id,
            "config_entry_id": "entry-1",
        }

        with (
            patch(
                "custom_components.vigieau.repairs.dr.async_get",
                return_value=device_registry,
            ),
            patch("custom_components.vigieau.repairs.er.async_get"),
            patch(
                "custom_components.vigieau.repairs.async_entries_for_device",
                return_value=[],
            ),
        ):
            self.assertTrue(_remove_orphaned_device(MagicMock(), issue_data))

        device_registry.async_remove_device.assert_called_once_with(device.id)

    def test_refuses_to_remove_device_with_entities(self):
        device = SimpleNamespace(
            id="orphaned-device",
            identifiers={(DOMAIN, "None")},
            primary_config_entry="entry-1",
        )
        device_registry = MagicMock()
        device_registry.async_get.return_value = device
        issue_data = {
            "device_id": device.id,
            "config_entry_id": "entry-1",
        }

        with (
            patch(
                "custom_components.vigieau.repairs.dr.async_get",
                return_value=device_registry,
            ),
            patch("custom_components.vigieau.repairs.er.async_get"),
            patch(
                "custom_components.vigieau.repairs.async_entries_for_device",
                return_value=[object()],
            ),
        ):
            self.assertFalse(_remove_orphaned_device(MagicMock(), issue_data))

        device_registry.async_remove_device.assert_not_called()
