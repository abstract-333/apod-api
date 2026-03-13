"""
Tests for application.page_not_found using pytest.

Checks that the internal _abort hook is invoked exactly once when the
page_not_found handler is called with various exception instances.
"""

from unittest.mock import Mock

import pytest

from apod_parser.apod_object_parser import get_data
import application


@pytest.mark.parametrize(
    "exc",
    [
        Exception("example exception"),
        ValueError("different exception"),
    ],
)
def test_page_not_found_calls_abort_once(
    monkeypatch: pytest.MonkeyPatch, exc: Exception
) -> None:
    """
    When page_not_found is invoked with an exception, it should call
    application._abort exactly once.
    """
    mock_abort = Mock()
    # Replace the real abort function with our mock
    monkeypatch.setattr(application, "_abort", mock_abort)

    # Call the function under test
    application.page_not_found(exc)

    # Assert it was called once (keeps behavior identical to original test)
    mock_abort.assert_called_once()
    assert get_data("DEMO_KEY")
