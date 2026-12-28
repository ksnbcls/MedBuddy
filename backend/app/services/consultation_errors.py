"""Domain errors raised by consultation persistence and orchestration."""


class ConsultationServiceError(Exception):
    """Base class for public consultation application errors."""


class ConsultationNotFoundError(ConsultationServiceError):
    """The consultation does not exist for the authenticated patient."""


class ConsultationConflictError(ConsultationServiceError):
    """The request lost a concurrency or lifecycle race."""


class ConsultationIncompleteError(ConsultationConflictError):
    """The patient must supply more required information before completion."""


class ConsultationStateError(ConsultationServiceError):
    """The persisted runtime state is missing, corrupt, or internally inconsistent."""


class ConsultationModelUnavailableError(ConsultationServiceError):
    """The configured model provider could not produce a reply."""


class ConsultationModelInvalidError(ConsultationServiceError):
    """The model output was invalid or failed medical-safety validation."""


class ConsultationSkillUnavailableError(ConsultationServiceError):
    """The persisted Skill cannot be resolved from the current registry."""


class ConsultationUnavailableError(ConsultationServiceError):
    """The persistence layer is unavailable."""
