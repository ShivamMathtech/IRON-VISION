from ironvision.core.config import ConfigManager


def test_default_configuration_loads():
    config = ConfigManager()
    assert isinstance(config.get("gesture_actions"), dict)
    assert "Open_Palm" in config.get("gesture_actions")
