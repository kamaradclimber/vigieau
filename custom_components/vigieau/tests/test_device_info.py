import unittest
from unittest.mock import MagicMock

from custom_components.vigieau import AlertLevelEntity, RestrictionMixin
from custom_components.vigieau.const import (
    CONF_CITY,
    CONF_INSEE_CODE,
    CONF_ZONE_TYPE,
    DEVICE_ID_KEY,
    DOMAIN,
)


class TestDeviceInfo(unittest.TestCase):
    def test_alert_and_restriction_entities_share_device_after_initial_refresh(self):
        config_data = {
            DEVICE_ID_KEY: "01234",
            CONF_CITY: "Example",
            CONF_INSEE_CODE: "01234",
            CONF_ZONE_TYPE: "AEP",
        }
        # The coordinator's persisted location has the INSEE code but not the
        # device_id field, as is the case after the initial refresh.
        coordinator = MagicMock()
        coordinator.location.return_value = {
            CONF_CITY: "Example",
            CONF_INSEE_CODE: "01234",
            CONF_ZONE_TYPE: "AEP",
        }

        alert_entity = MagicMock()
        alert_entity.coordinator = coordinator
        alert_entity._config_entry.data = config_data
        alert_device = AlertLevelEntity.build_device(alert_entity)

        restriction_entity = MagicMock()
        restriction_entity._config_entry.data = config_data
        restriction_device = RestrictionMixin.build_device(restriction_entity)

        expected_identifiers = {(DOMAIN, "01234")}
        self.assertEqual(expected_identifiers, alert_device["identifiers"])
        self.assertEqual(expected_identifiers, restriction_device["identifiers"])
