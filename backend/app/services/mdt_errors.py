"""Domain errors for MDT consultation foundation services."""


class MdtConsultationServiceError(Exception):
    """Base class for MDT consultation application errors."""


class MdtConsultationNotFoundError(MdtConsultationServiceError):
    """The consultation does not exist or is not visible to the caller."""


class MdtPatientNotFoundError(MdtConsultationServiceError):
    """The patient does not exist or is not accessible to the doctor."""


class MdtConsultationForbiddenError(MdtConsultationServiceError):
    """The caller is visible to the consultation but lacks the required role."""


class MdtParticipantInvalidError(MdtConsultationServiceError):
    """One or more selected doctors cannot participate in the consultation."""


class MdtConsultationConflictError(MdtConsultationServiceError):
    """The request conflicts with existing MDT data."""


class MdtConsultationStateError(MdtConsultationServiceError):
    """Persisted MDT data is internally inconsistent."""


class MdtConsultationUnavailableError(MdtConsultationServiceError):
    """MDT persistence is currently unavailable."""
