"""Tests for the DiveraControl service module."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import Context, HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)

from custom_components.diveracontrol.const import DOMAIN
from custom_components.diveracontrol.service import (
    POST_ALARM_VALIDATION_RULES,
    POST_CLOSE_ALARM_VALIDATION_RULES,
    POST_CONFIRM_ALARM_VALIDATION_RULES,
    POST_MESSAGE_VALIDATION_RULES,
    PUT_ALARM_VALIDATION_RULES,
    _resolve_alarm_id,
    POST_USING_VEHICLE_CREW_VALIDATION_RULES,
    POST_USING_VEHICLE_PROPERTY_VALIDATION_RULES,
    POST_VEHICLE_VALIDATION_RULES,
    _build_payload,
    _validate_data,
    async_register_services,
    handle_post_alarm,
    handle_post_close_alarm,
    handle_post_message,
    handle_post_news,
    handle_post_using_vehicle_crew,
    handle_post_using_vehicle_property,
    handle_post_vehicle_status,
    handle_put_alarm,
)


class TestValidateData:
    """Test validation function."""

    def test_validate_data_success(self):
        """Test successful validation."""
        data = {"vehicle": [123]}
        # Should not raise any exception
        _validate_data(data, POST_VEHICLE_VALIDATION_RULES)

    def test_validate_data_failure_no_vehicle_id(self):
        """Test validation failure for missing vehicle_id."""
        data = {}
        with pytest.raises(ServiceValidationError) as exc_info:
            _validate_data(data, POST_VEHICLE_VALIDATION_RULES)

        assert exc_info.value.translation_key == "no_vehicle_id"
        assert exc_info.value.translation_domain == DOMAIN

    def test_validate_data_failure_no_alarm_title(self):
        """Test validation failure for missing alarm title."""
        data = {"notification_type": 1}
        with pytest.raises(ServiceValidationError) as exc_info:
            _validate_data(data, POST_ALARM_VALIDATION_RULES)

        assert exc_info.value.translation_key == "no_alarm_title"

    def test_validate_data_failure_with_callable_placeholders(self):
        """Test validation failure with callable translation placeholders."""
        data = {"vehicle": [123, 456], "mode": "add"}
        with pytest.raises(ServiceValidationError) as exc_info:
            _validate_data(data, POST_USING_VEHICLE_CREW_VALIDATION_RULES)

        # Should fail on vehicle_count validation
        assert exc_info.value.translation_key == "invalid_number_of_vehicles"
        assert exc_info.value.translation_placeholders == {"num_vehicles": "2"}

    def test_validate_data_failure_vehicle_property_multiple_vehicles(self):
        """Test that vehicle property service rejects multiple vehicles."""
        data = {"vehicle": [123, 456]}
        with pytest.raises(ServiceValidationError) as exc_info:
            _validate_data(data, POST_USING_VEHICLE_PROPERTY_VALIDATION_RULES)
        assert exc_info.value.translation_key == "invalid_number_of_vehicles"
        assert exc_info.value.translation_placeholders == {"num_vehicles": "2"}

    def test_validate_data_success_vehicle_property_single_vehicle(self):
        """Test that vehicle property service accepts a single vehicle."""
        data = {"vehicle": [123]}
        _validate_data(data, POST_USING_VEHICLE_PROPERTY_VALIDATION_RULES)


class TestBuildPayload:
    """Test payload building function."""

    def test_build_payload_flat(self):
        """Test building flat payload without keys."""
        data = {
            "vehicle_id": 123,
            "fmsstatus": 2,
            "device_id": "test_device",
            "cluster_id": "test_cluster",
            "extra": "value",
        }
        payload = _build_payload(data, keys=None)

        assert payload == {"vehicle_id": 123, "fmsstatus": 2, "extra": "value"}
        assert "device_id" not in payload
        assert "cluster_id" not in payload

    def test_build_payload_with_single_key(self):
        """Test building payload with single key."""
        data = {"title": "Test Alarm", "notification_type": 3, "device_id": "test"}
        payload = _build_payload(data, keys={"Alarm": {}})

        assert "Alarm" in payload
        assert payload["Alarm"] == {"title": "Test Alarm", "notification_type": 3}

    def test_build_payload_with_multiple_keys(self):
        """Test building payload with multiple keys."""
        data = {"title": "News", "text": "Content"}
        survey_data = {"answers": ["Yes", "No"], "sorting": ["Yes", "No"]}
        payload = _build_payload(data, keys={"News": {}, "newssurvey": survey_data})

        assert "News" in payload
        assert "newssurvey" in payload
        assert payload["newssurvey"] == survey_data

    def test_build_payload_with_specific_data(self):
        """Test building payload with specific data in keys."""
        data = {"text": "Test message"}
        payload = _build_payload(
            data, keys={"Message": {"message_channel_id": 456, "text": "Test message"}}
        )

        assert payload == {
            "Message": {"message_channel_id": 456, "text": "Test message"}
        }

    def test_build_payload_exclude_keys(self):
        """Test building payload with excluded keys."""
        data = {
            "title": "Test",
            "newssurvey_answers": "data",
            "newssurvey_sorting": "abc",
            "vehicle_id": 123,
        }
        exclude = {k for k in data if k.startswith("newssurvey_")}
        payload = _build_payload(data, keys={"News": {}}, exclude_keys=exclude)

        # Only device_id and cluster_id are excluded by default, not vehicle_id
        assert payload["News"] == {"title": "Test", "vehicle_id": 123}
        assert "newssurvey_answers" not in payload["News"]
        assert "newssurvey_sorting" not in payload["News"]

    def test_build_payload_none_values_excluded(self):
        """Test that None values are excluded from payload."""
        data = {"title": "Test", "description": None, "priority": 1}
        payload = _build_payload(data, keys=None)

        assert "description" not in payload
        assert payload == {"title": "Test", "priority": 1}


@pytest.fixture
def mock_hass():
    """Create a mock HomeAssistant instance."""
    return MagicMock(spec=HomeAssistant)


@pytest.fixture
def mock_api_instance():
    """Create a mock API instance."""
    api = AsyncMock()
    api.ucr_id = "test_cluster"
    api.permissions = MagicMock()
    api.post_vehicle_status = AsyncMock()
    api.post_alarms = AsyncMock()
    api.put_alarms = AsyncMock()
    api.post_close_alarm = AsyncMock()
    api.post_message = AsyncMock()
    api.post_using_vehicle_property = AsyncMock()
    api.post_using_vehicle_crew = AsyncMock()
    api.post_news = AsyncMock()
    return api


@pytest.fixture
def mock_service_call():
    """Create a mock ServiceCall."""
    call = MagicMock(spec=ServiceCall)
    call.service = "test_service"
    call.data = {}
    return call


class TestHandlePostVehicleStatus:
    """Test handle_post_vehicle_status handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful vehicle status update."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "fmsstatus": 2,
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_vehicle_status(mock_hass, mock_service_call)

        # Payload includes vehicle since no keys are specified in _build_payload
        mock_api_instance.post_vehicle_status.assert_called_once_with(
            123, {"vehicle": [123], "fmsstatus": 2}
        )

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_api_error(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test handling of API error."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "fmsstatus": 2,
        }
        mock_get_coordinator.return_value = mock_api_instance
        mock_api_instance.post_vehicle_status.side_effect = HomeAssistantError(
            "API Error"
        )

        with pytest.raises(HomeAssistantError):
            await handle_post_vehicle_status(mock_hass, mock_service_call)

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    async def test_validation_error(self, mock_normalize, mock_hass, mock_service_call):
        """Test validation error for missing vehicle_id."""
        mock_normalize.return_value = {"device_id": "test_device"}

        with pytest.raises(ServiceValidationError):
            await handle_post_vehicle_status(mock_hass, mock_service_call)


class TestHandlePostAlarm:
    """Test handle_post_alarm handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful alarm creation."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "title": "Fire Alert",
            "notification_type": 3,
            "group": [5],
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_alarm(mock_hass, mock_service_call)

        mock_api_instance.post_alarms.assert_called_once()
        call_args = mock_api_instance.post_alarms.call_args[0][0]
        assert "Alarm" in call_args
        assert call_args["Alarm"]["title"] == "Fire Alert"

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_api_error(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test handling of API error."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "title": "Fire Alert",
            "notification_type": 3,
            "group": [5],
        }
        mock_get_coordinator.return_value = mock_api_instance
        mock_api_instance.post_alarms.side_effect = HomeAssistantError("API Error")

        with pytest.raises(HomeAssistantError):
            await handle_post_alarm(mock_hass, mock_service_call)


class TestResolveAlarmIdUseLastAlarm:
    """Test alarm ID resolution with the use_last_alarm toggle."""

    def _coordinator(self, last_alarm=None):
        coordinator = MagicMock()
        coordinator.data = {
            "alarm": {"last_alarm": last_alarm, "items": {"789": last_alarm}}
        }
        return coordinator

    def test_use_last_alarm_resolves_from_coordinator(self):
        """Toggle set: alarm id is read from coordinator last_alarm."""
        data = {"use_last_alarm": True, "alarm_id": [111]}
        coordinator = self._coordinator({"id": 789})
        assert _resolve_alarm_id(data, coordinator) == 789

    def test_use_last_alarm_without_alarm_raises(self):
        """Toggle set but no last alarm available: ServiceValidationError."""
        data = {"use_last_alarm": True}
        with pytest.raises(ServiceValidationError) as exc_info:
            _resolve_alarm_id(data, self._coordinator(None))
        assert exc_info.value.translation_key == "no_last_alarm"

    def test_without_toggle_resolves_alarm_id(self):
        """Toggle not set: regular alarm_id resolution."""
        data = {"alarm_id": [789]}
        assert _resolve_alarm_id(data, self._coordinator(None)) == 789

    def test_validation_accepts_toggle_only(self):
        """alarm_id rules pass when only the toggle is set."""
        for rules in (
            PUT_ALARM_VALIDATION_RULES,
            POST_CLOSE_ALARM_VALIDATION_RULES,
            POST_CONFIRM_ALARM_VALIDATION_RULES,
        ):
            _validate_data(
                {"use_last_alarm": True, "title": "t", "notification_type": 1},
                {k: r for k, r in rules.items() if k == "alarm_id"},
            )

    def test_validation_fails_without_toggle_and_id(self):
        """alarm_id rules fail when neither toggle nor alarm_id is set."""
        with pytest.raises(ServiceValidationError) as exc_info:
            _validate_data({}, PUT_ALARM_VALIDATION_RULES)
        assert exc_info.value.translation_key == "no_alarm_id"

    def test_validation_fails_with_toggle_false_and_no_alarm_id(self):
        """GUI default case: use_last_alarm False and no alarm_id given."""
        data = {"use_last_alarm": False}
        for rules in (
            PUT_ALARM_VALIDATION_RULES,
            POST_CLOSE_ALARM_VALIDATION_RULES,
            POST_CONFIRM_ALARM_VALIDATION_RULES,
        ):
            with pytest.raises(ServiceValidationError) as exc_info:
                _validate_data(
                    {**data, "title": "t", "notification_type": 1, "id": 2},
                    rules,
                )
            assert exc_info.value.translation_key == "no_alarm_id"
        with pytest.raises(ServiceValidationError) as exc_info:
            _validate_data(data, POST_MESSAGE_VALIDATION_RULES)
        assert exc_info.value.translation_key == "no_message_channel_or_alarm_id"

    def test_message_rules_with_toggle(self):
        """post_message rules accept the toggle as alarm source."""
        _validate_data(
            {"use_last_alarm": True, "text": "Test"}, POST_MESSAGE_VALIDATION_RULES
        )
        with pytest.raises(ServiceValidationError):
            _validate_data(
                {"message_channel_id": 5, "use_last_alarm": True},
                POST_MESSAGE_VALIDATION_RULES,
            )
        with pytest.raises(ServiceValidationError):
            _validate_data({}, POST_MESSAGE_VALIDATION_RULES)


class TestHandlePutAlarm:
    """Test handle_put_alarm handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful alarm update."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "alarm_id": 789,
            "title": "Updated Alert",
            "notification_type": 3,
            "group": [5],
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_put_alarm(mock_hass, mock_service_call)

        mock_api_instance.put_alarms.assert_called_once()
        call_args = mock_api_instance.put_alarms.call_args
        assert call_args[0][0] == 789  # alarm_id
        assert "Alarm" in call_args[0][1]


class TestHandlePutAlarmUseLastAlarm:
    """Test handle_put_alarm with use_last_alarm toggle."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success_with_toggle(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Toggle set: alarm id resolved from coordinator last_alarm."""
        mock_coordinator = MagicMock()
        mock_coordinator.data = {
            "alarm": {"last_alarm": {"id": 789}, "items": {"789": {"id": 789}}}
        }
        mock_coordinator.async_request_refresh = AsyncMock()
        mock_normalize.return_value = {
            "device_id": "test_device",
            "use_last_alarm": True,
            "title": "Updated Alert",
            "notification_type": 3,
            "group": [5],
        }
        mock_get_coordinator.side_effect = [
            mock_coordinator,
            mock_api_instance,
        ]
        await handle_put_alarm(mock_hass, mock_service_call)
        mock_api_instance.put_alarms.assert_called_once()
        call_args = mock_api_instance.put_alarms.call_args
        assert call_args[0][0] == 789
        assert "use_last_alarm" not in call_args[0][1]["Alarm"]


class TestHandlePostCloseAlarm:
    """Test handle_post_close_alarm handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful alarm closing."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "alarm_id": 789,
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_close_alarm(mock_hass, mock_service_call)

        mock_api_instance.post_close_alarm.assert_called_once()
        call_args = mock_api_instance.post_close_alarm.call_args
        assert call_args[0][0] == 789  # alarm_id as second argument


class TestHandlePostMessage:
    """Test handle_post_message handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success_with_message_channel_id(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful message posting with direct message_channel_id."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "message_channel_id": 456,
            "text": "Test message",
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_message(mock_hass, mock_service_call)

        mock_api_instance.post_message.assert_called_once()
        call_args = mock_api_instance.post_message.call_args[0][0]
        assert "Message" in call_args
        assert call_args["Message"]["message_channel_id"] == 456

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success_with_alarm_id(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful message posting using alarm_id to find channel."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "alarm_id": 789,
            "text": "Test message",
        }
        mock_coord_data = MagicMock()
        mock_coord_data.get.return_value = {"items": {789: {"message_channel_id": 999}}}
        # Create a mock coordinator with async_request_refresh
        mock_coordinator = AsyncMock()
        mock_coordinator.async_request_refresh = AsyncMock()
        # _prepare_data calls get_ucr_data_from_device twice (for coordinator and api)
        # and handle_post_message calls it once more for data
        mock_get_coordinator.side_effect = [
            mock_coordinator,
            mock_api_instance,
            mock_coord_data,
        ]

        await handle_post_message(mock_hass, mock_service_call)

        mock_api_instance.post_message.assert_called_once()
        call_args = mock_api_instance.post_message.call_args[0][0]
        assert call_args["Message"]["message_channel_id"] == 999

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_no_message_channel_found(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_service_call,
    ):
        """Test error when no message channel can be determined."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "alarm_id": 789,
            "text": "Test message",
        }
        mock_coord_data = MagicMock()
        mock_coord_data.get.return_value = {"items": {}}
        mock_get_coordinator.return_value = mock_coord_data

        with pytest.raises(ServiceValidationError) as exc_info:
            await handle_post_message(mock_hass, mock_service_call)

        assert exc_info.value.translation_key == "no_message_channel"


class TestHandlePostUsingVehicleProperty:
    """Test handle_post_using_vehicle_property handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful vehicle property update."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "property1": "value1",
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_using_vehicle_property(mock_hass, mock_service_call)

        mock_api_instance.post_using_vehicle_property.assert_called_once_with(
            123, {"property1": "value1"}
        )


class TestHandlePostUsingVehicleCrew:
    """Test handle_post_using_vehicle_crew handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_add_crew(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test adding crew members."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "mode": "add",
            "crew": [456, 789],
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_using_vehicle_crew(mock_hass, mock_service_call)

        call_args = mock_api_instance.post_using_vehicle_crew.call_args
        assert call_args[0][0] == 123  # vehicle_id
        assert call_args[0][1] == "add"  # mode
        assert "Crew" in call_args[0][2]
        assert call_args[0][2]["Crew"]["add"] == [456, 789]

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_remove_crew(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test removing crew members."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "mode": "remove",
            "crew": [456],
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_using_vehicle_crew(mock_hass, mock_service_call)

        call_args = mock_api_instance.post_using_vehicle_crew.call_args
        assert call_args[0][2]["Crew"]["remove"] == [456]

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_reset_crew(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test resetting crew."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "mode": "reset",
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_using_vehicle_crew(mock_hass, mock_service_call)

        call_args = mock_api_instance.post_using_vehicle_crew.call_args
        assert call_args[0][2] == {}  # Empty payload for reset

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_invalid_mode(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test invalid crew mode."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "vehicle": [123],
            "mode": "invalid",
        }
        mock_get_coordinator.return_value = mock_api_instance

        with pytest.raises(ServiceValidationError) as exc_info:
            await handle_post_using_vehicle_crew(mock_hass, mock_service_call)

        assert exc_info.value.translation_key == "invalid_mode"


class TestHandlePostNews:
    """Test handle_post_news handler."""

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success_without_survey(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful news posting without survey."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "title": "Important News",
            "notification_type": 3,
            "text": "News content",
            "group": [1, 2],  # Required for notification_type 3
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_news(mock_hass, mock_service_call)

        mock_api_instance.post_news.assert_called_once()
        call_args = mock_api_instance.post_news.call_args[0][0]
        assert "News" in call_args
        assert call_args["News"]["title"] == "Important News"

    @patch("custom_components.diveracontrol.service.normalize_service_call_data")
    @patch("custom_components.diveracontrol.service.get_ucr_data_from_device")
    async def test_success_with_survey(
        self,
        mock_get_coordinator,
        mock_normalize,
        mock_hass,
        mock_api_instance,
        mock_service_call,
    ):
        """Test successful news posting with survey."""
        mock_normalize.return_value = {
            "device_id": "test_device",
            "title": "Survey News",
            "notification_type": 3,
            "survey": True,
            "newssurvey_answers": ["Yes", "No"],
            "newssurvey_sorting": ["Yes", "No"],
            "group": [1, 2],  # Required for notification_type 3
        }
        mock_get_coordinator.return_value = mock_api_instance

        await handle_post_news(mock_hass, mock_service_call)

        call_args = mock_api_instance.post_news.call_args[0][0]
        assert "News" in call_args
        assert "NewsSurvey" in call_args
        assert call_args["NewsSurvey"]["answers"] == ["Yes", "No"]
        assert call_args["NewsSurvey"]["sorting"] == ["Yes", "No"]


class TestAsyncRegisterServices:
    """Test service registration."""

    def test_register_all_services(self, mock_hass):
        """Test that all services are registered."""
        # Setup services mock
        mock_hass.services = MagicMock()
        mock_hass.services.async_register = MagicMock()

        async_register_services(mock_hass, DOMAIN)

        # Verify all 11 services were registered
        assert mock_hass.services.async_register.call_count == 11

        # Verify service names
        registered_services = [
            call[0][1] for call in mock_hass.services.async_register.call_args_list
        ]
        expected_services = [
            "request_refresh",
            "post_vehicle_status",
            "post_alarm",
            "put_alarm",
            "post_close_alarm",
            "post_confirm_alarm",
            "post_message",
            "post_using_vehicle_property",
            "post_using_vehicle_crew",
            "post_news",
            "post_user_status",
        ]
        for service in expected_services:
            assert service in registered_services


@pytest.mark.parametrize("value", ["2,5", ["2", "5"], [2, 5]])
async def test_alarm_status_filter_payload(hass, value):
    coordinator = MagicMock(async_request_refresh=AsyncMock(), last_update_success=True)
    api = MagicMock(read_only=False, post_alarms=AsyncMock())
    call = MagicMock(
        data={
            "device_id": "test",
            "notification_type": "1",
            "title": "Test",
            "status": value,
            "notification_filter_status": True,
        }
    )
    with patch(
        "custom_components.diveracontrol.service.get_ucr_data_from_device",
        side_effect=[coordinator, api],
    ):
        await handle_post_alarm(hass, call)
    assert api.post_alarms.await_args.args[0]["Alarm"]["status"] == [2, 5]


@pytest.mark.parametrize("number", [3, "3", 4, "4"])
def test_enforce_alarm_recipients(number):
    with pytest.raises(ServiceValidationError):
        _validate_data(
            {"title": "Test", "notification_type": number}, POST_ALARM_VALIDATION_RULES
        )


async def test_writes_require_admin_and_healthy_writable_account(
    hass, hass_read_only_user, hass_admin_user
):
    async_register_services(hass, DOMAIN)
    coordinator = MagicMock(async_request_refresh=AsyncMock(), last_update_success=True)
    api = MagicMock(read_only=False, post_alarms=AsyncMock())

    async def submit(user):
        await hass.services.async_call(
            DOMAIN,
            "post_alarm",
            {"device_id": "test", "notification_type": "1", "title": "Test"},
            blocking=True,
            context=Context(user_id=user.id),
        )

    with patch(
        "custom_components.diveracontrol.service.get_ucr_data_from_device",
        side_effect=lambda h, d, key=None: api if key else coordinator,
    ):
        with pytest.raises(Unauthorized):
            await submit(hass_read_only_user)
        coordinator.last_update_success = False
        with pytest.raises(ServiceValidationError, match="stale_permissions"):
            await submit(hass_admin_user)
        coordinator.last_update_success = True
        api.read_only = True
        with pytest.raises(ServiceValidationError, match="api_read_only"):
            await submit(hass_admin_user)
        api.post_alarms.assert_not_awaited()
        api.read_only = False
        await submit(hass_admin_user)
        api.post_alarms.assert_awaited_once()


async def test_unknown_result_refreshes_without_repeating(hass):
    coordinator = MagicMock(async_request_refresh=AsyncMock(), last_update_success=True)
    api = MagicMock(
        read_only=False,
        post_alarms=AsyncMock(
            side_effect=HomeAssistantError(
                translation_domain=DOMAIN, translation_key="api_write_unknown"
            )
        ),
    )
    call = MagicMock(
        data={"device_id": "test", "notification_type": "1", "title": "Test"}
    )
    with patch(
        "custom_components.diveracontrol.service.get_ucr_data_from_device",
        side_effect=[coordinator, api],
    ), pytest.raises(HomeAssistantError) as err:
        await handle_post_alarm(hass, call)
    assert err.value.translation_key == "api_write_unknown"
    api.post_alarms.assert_awaited_once()
    coordinator.async_request_refresh.assert_awaited_once()


@pytest.mark.parametrize("text", [None, "", "  "])
def test_message_requires_text(text):
    with pytest.raises(ServiceValidationError) as err:
        _validate_data(
            {"message_channel_id": 1, "text": text}, POST_MESSAGE_VALIDATION_RULES
        )
    assert err.value.translation_key == "no_message_text"


@pytest.mark.parametrize(
    "flag, expected",
    [("false", 111), ("true", 789), (False, 111), ("typo", None), (2, None)],
)
async def test_registered_close_alarm_target(hass, mock_api_instance, flag, expected):
    """The service must not treat a false string as a request for the latest alarm."""
    async_register_services(hass, DOMAIN)
    coord = MagicMock(
        data={"alarm": {"last_alarm": {"id": 789}, "items": {"789": {"id": 789}}}}
    )
    coord.async_request_refresh = AsyncMock()
    with patch(
        "custom_components.diveracontrol.service.get_ucr_data_from_device",
        side_effect=[coord, mock_api_instance],
    ):
        call = hass.services.async_call(
            DOMAIN,
            "post_close_alarm",
            {"device_id": "test", "alarm_id": 111, "use_last_alarm": flag},
            blocking=True,
        )
        if expected is None:
            with pytest.raises(ServiceValidationError):
                await call
            mock_api_instance.post_close_alarm.assert_not_called()
        else:
            await call
            assert mock_api_instance.post_close_alarm.await_args.args[0] == expected


def test_archived_alarm_is_display_only():
    coord = MagicMock(data={"alarm": {"last_alarm": {"id": 789}, "items": {}}})
    with pytest.raises(ServiceValidationError):
        _resolve_alarm_id({"use_last_alarm": True}, coord)


@pytest.mark.parametrize("mode", ["duplicate", "denied", "partial"])
async def test_vehicle_batch(hass, mock_api_instance, mode):
    """Check all targets up front and reconcile once even after partial success."""
    api = mock_api_instance
    api.permissions.can_write_vehicle_status.side_effect = (
        lambda uid: mode != "denied" or uid == 7
    )
    api.post_vehicle_status.side_effect = [None, HomeAssistantError("test")]
    coord = MagicMock()
    coord.async_request_refresh = AsyncMock()
    targets = [7, "7"] if mode == "duplicate" else [7, 8, 9]
    call = ServiceCall(
        hass,
        DOMAIN,
        "post_vehicle_status",
        {"device_id": "test", "vehicle": targets, "fmsstatus": 2},
    )
    with patch(
        "custom_components.diveracontrol.service.get_ucr_data_from_device",
        side_effect=[coord, api],
    ):
        if mode == "duplicate":
            await handle_post_vehicle_status(hass, call)
            api.post_vehicle_status.assert_awaited_once()
        elif mode == "denied":
            with pytest.raises(ServiceValidationError):
                await handle_post_vehicle_status(hass, call)
            api.post_vehicle_status.assert_not_called()
            coord.async_request_refresh.assert_not_called()
            return
        else:
            with pytest.raises(HomeAssistantError) as err:
                await handle_post_vehicle_status(hass, call)
            assert err.value.translation_placeholders == {
                "completed": "7",
                "failed": "8",
                "pending": "9",
            }
            assert api.post_vehicle_status.await_count == 2
        coord.async_request_refresh.assert_awaited_once()
