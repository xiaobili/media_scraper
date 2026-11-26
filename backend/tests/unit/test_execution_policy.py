from app.domain.services.execution_policy import effective_execution_workers


def test_local_library_uses_the_configured_value() -> None:
    assert effective_execution_workers(1, "local") == 1
    assert effective_execution_workers(8, "local") == 8


def test_openlist_is_capped_at_four() -> None:
    assert effective_execution_workers(16, "openlist") == 4
    assert effective_execution_workers(2, "openlist") == 2


def test_values_are_clamped_to_the_supported_range() -> None:
    assert effective_execution_workers(0, "local") == 1
    assert effective_execution_workers(99, "local") == 16
