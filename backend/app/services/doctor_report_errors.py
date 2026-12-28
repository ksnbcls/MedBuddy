"""Application errors for doctor-facing AI report review."""


class DoctorReportServiceError(Exception):
    """Base class for doctor report review errors."""


class DoctorReportNotFoundError(DoctorReportServiceError):
    """The report does not exist or is not visible to the current doctor."""


class DoctorReportConflictError(DoctorReportServiceError):
    """The report has already been reviewed or lost a review race."""


class DoctorReportStateError(DoctorReportServiceError):
    """The report, consultation, or review task data is invalid."""


class DoctorReportUnavailableError(DoctorReportServiceError):
    """The review or audit persistence layer is unavailable."""
