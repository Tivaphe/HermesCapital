from hermes_capital.core.health import HealthCheck, HealthReport, HealthStatus


def test_report_is_not_ready_when_database_is_not_initialized() -> None:
    report = HealthReport(
        (
            HealthCheck("configuration", HealthStatus.OK, "valid"),
            HealthCheck("database", HealthStatus.NOT_INITIALIZED, "missing"),
        )
    )

    assert report.status is HealthStatus.NOT_INITIALIZED


def test_error_has_priority() -> None:
    report = HealthReport(
        (
            HealthCheck("database", HealthStatus.NOT_INITIALIZED, "missing"),
            HealthCheck("configuration", HealthStatus.ERROR, "invalid"),
        )
    )

    assert report.status is HealthStatus.ERROR
