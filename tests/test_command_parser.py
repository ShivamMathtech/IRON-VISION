from ironvision.control.command_parser import CommandParser


def test_open_chrome():
    parsed = CommandParser().parse("Open Chrome")
    assert parsed.action == "launch_app"
    assert parsed.value == "Chrome"


def test_screenshot():
    parsed = CommandParser().parse("Jarvis take a screenshot")
    assert parsed.action == "screenshot"


def test_shutdown_requires_confirmation():
    parsed = CommandParser().parse("shut down the laptop")
    assert parsed.action == "shutdown"
    assert parsed.requires_confirmation is True


def test_unknown_command():
    parsed = CommandParser().parse("make tea")
    assert parsed.action is None
