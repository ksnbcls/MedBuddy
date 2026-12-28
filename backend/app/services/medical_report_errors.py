"""Domain errors raised by AI medical report generation and queries."""


class MedicalReportServiceError(Exception):
    """Base class for public medical-report application errors."""


class MedicalReportNotFoundError(MedicalReportServiceError):
    """The consultation or report does not exist for the authenticated patient."""


class MedicalReportConflictError(MedicalReportServiceError):
    """The consultation cannot currently produce a report."""


class MedicalReportStateError(MedicalReportServiceError):
    """Persisted consultation or report state is corrupt or inconsistent."""


class MedicalReportModelUnavailableError(MedicalReportServiceError):
    """The configured model provider could not produce report analysis."""


class MedicalReportModelInvalidError(MedicalReportServiceError):
    """Report model output was invalid or failed medical-safety validation."""


class MedicalReportUnavailableError(MedicalReportServiceError):
    """Report persistence is currently unavailable."""
