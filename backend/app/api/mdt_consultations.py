"""Patient and doctor APIs for MDT consultation foundation."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_doctor_id,
    get_current_patient_id,
    get_mdt_background_runner,
    get_mdt_consultation_service,
    get_mdt_message_service,
)
from app.db.session import get_db
from app.schemas.enums import MdtConsultationStatus
from app.schemas.mdt import (
    MdtConsultationCreateRequest,
    MdtConsultationListResponse,
    MdtConsultationRead,
    MdtDoctorConsultationListResponse,
    MdtDoctorConsultationRead,
    MdtDoctorDeclineRequest,
    MdtDoctorParticipationRead,
    MdtMessageCreateRequest,
    MdtMessageListResponse,
    MdtMessageRead,
    MdtPatientDeclineRequest,
    MdtPatientParticipationRead,
)
from app.services.mdt_consultation_service import MdtConsultationService
from app.services.mdt_errors import (
    MdtConsultationConflictError,
    MdtConsultationForbiddenError,
    MdtConsultationNotFoundError,
    MdtConsultationStateError,
    MdtConsultationUnavailableError,
    MdtParticipantInvalidError,
    MdtPatientNotFoundError,
)
from app.services.mdt_message_service import MdtMessageService

router = APIRouter()


@contextmanager
def _translate_mdt_errors() -> Iterator[None]:
    try:
        yield
    except MdtPatientNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient was not found",
        ) from None
    except MdtConsultationNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MDT consultation was not found",
        ) from None
    except MdtConsultationForbiddenError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the initiating doctor can control the consultation",
        ) from None
    except MdtParticipantInvalidError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="One or more invited doctors are unavailable",
        ) from None
    except (
        MdtConsultationConflictError,
        MdtConsultationStateError,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="MDT consultation cannot be used in its current state",
        ) from None
    except MdtConsultationUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MDT consultation is temporarily unavailable",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MDT consultation persistence is unavailable",
        ) from None


@router.post(
    "/doctor/mdt-consultations",
    response_model=MdtConsultationRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an MDT consultation as the initiating doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        404: {"description": "Patient was not found"},
        409: {"description": "MDT consultation could not be created"},
        422: {"description": "Request validation failed or a doctor is unavailable"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def create_mdt_consultation(
    request: MdtConsultationCreateRequest,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.create(doctor_id, request)


@router.get(
    "/doctor/mdt-consultations",
    response_model=MdtDoctorConsultationListResponse,
    summary="List MDT consultations visible to the current doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        409: {"description": "Persisted MDT state is invalid"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def list_doctor_mdt_consultations(
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    consultation_status: Annotated[
        MdtConsultationStatus | None,
        Query(alias="status"),
    ] = None,
) -> MdtDoctorConsultationListResponse:
    with _translate_mdt_errors():
        return service.list_doctor(
            doctor_id,
            page=page,
            page_size=page_size,
            status=consultation_status,
        )


@router.get(
    "/doctor/mdt-consultations/{consultation_id}",
    response_model=MdtDoctorConsultationRead,
    summary="Get one MDT consultation visible to the current doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Persisted MDT state is invalid"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def get_doctor_mdt_consultation(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtDoctorConsultationRead:
    with _translate_mdt_errors():
        return service.get_doctor_detail(doctor_id, consultation_id)


@router.get(
    "/mdt-consultations",
    response_model=MdtConsultationListResponse,
    summary="List the current patient's MDT consultations",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        409: {"description": "Persisted MDT state is invalid"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def list_patient_mdt_consultations(
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    consultation_status: Annotated[
        MdtConsultationStatus | None,
        Query(alias="status"),
    ] = None,
) -> MdtConsultationListResponse:
    with _translate_mdt_errors():
        return service.list_patient(
            patient_id,
            page=page,
            page_size=page_size,
            status=consultation_status,
        )


@router.get(
    "/mdt-consultations/{consultation_id}",
    response_model=MdtConsultationRead,
    summary="Get one MDT consultation owned by the current patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Persisted MDT state is invalid"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def get_patient_mdt_consultation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.get_patient_detail(patient_id, consultation_id)


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/accept",
    response_model=MdtConsultationRead,
    summary="Accept an MDT consultation invitation as an invited doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Invitation was already answered or cannot be changed"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def accept_doctor_mdt_invitation(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.accept_doctor_invitation(doctor_id, consultation_id)


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/decline",
    response_model=MdtDoctorParticipationRead,
    summary="Decline an MDT consultation invitation as an invited doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Invitation was already answered or cannot be changed"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def decline_doctor_mdt_invitation(
    consultation_id: int,
    request: MdtDoctorDeclineRequest,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtDoctorParticipationRead:
    with _translate_mdt_errors():
        return service.decline_doctor_invitation(
            doctor_id,
            consultation_id,
            request,
        )


@router.post(
    "/mdt-consultations/{consultation_id}/accept",
    response_model=MdtConsultationRead,
    summary="Accept an MDT consultation invitation as the patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Invitation was already answered or cannot be changed"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def accept_patient_mdt_invitation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.accept_patient_invitation(patient_id, consultation_id)


@router.post(
    "/mdt-consultations/{consultation_id}/decline",
    response_model=MdtPatientParticipationRead,
    summary="Decline an MDT consultation invitation as the patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Invitation was already answered or cannot be changed"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def decline_patient_mdt_invitation(
    consultation_id: int,
    request: MdtPatientDeclineRequest,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtPatientParticipationRead:
    with _translate_mdt_errors():
        return service.decline_patient_invitation(
            patient_id,
            consultation_id,
            request,
        )


@router.post(
    "/mdt-consultations/{consultation_id}/join",
    response_model=MdtConsultationRead,
    summary="Join the MDT consultation room as the patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Patient cannot join in the current state"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def join_patient_mdt_consultation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.join_consultation(patient_id, consultation_id)


@router.post(
    "/mdt-consultations/{consultation_id}/leave",
    response_model=MdtConsultationRead,
    summary="Leave the MDT consultation room as the patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Patient is not in the consultation room"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def leave_patient_mdt_consultation(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.leave_consultation(patient_id, consultation_id)


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/start",
    response_model=MdtConsultationRead,
    summary="Start the formal MDT consultation as the initiating doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Initiating doctor permission is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "MDT consultation cannot start in its current state"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def start_mdt_consultation(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.start_consultation(doctor_id, consultation_id)


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/complete",
    response_model=MdtConsultationRead,
    summary="Complete the formal MDT consultation as the initiating doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Initiating doctor permission is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "MDT consultation cannot complete in its current state"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def complete_mdt_consultation(
    consultation_id: int,
    background_tasks: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
    background_runner: Annotated[
        Callable[[int, Any], None],
        Depends(get_mdt_background_runner),
    ],
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        result = service.complete_consultation(doctor_id, consultation_id)
    background_tasks.add_task(
        background_runner,
        consultation_id,
        db.get_bind(),
    )
    return result


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/cancel",
    response_model=MdtConsultationRead,
    summary="Cancel the formal MDT consultation as the initiating doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Initiating doctor permission is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "MDT consultation cannot be cancelled in its current state"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def cancel_mdt_consultation(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtConsultationService,
        Depends(get_mdt_consultation_service),
    ],
) -> MdtConsultationRead:
    with _translate_mdt_errors():
        return service.cancel_consultation(doctor_id, consultation_id)


@router.get(
    "/doctor/mdt-consultations/{consultation_id}/messages",
    response_model=MdtMessageListResponse,
    summary="List MDT messages visible to the current doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Persisted MDT state is invalid"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def list_doctor_mdt_messages(
    consultation_id: int,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtMessageService,
        Depends(get_mdt_message_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    after_sequence_no: Annotated[
        int | None,
        Query(alias="afterSequenceNo", ge=0),
    ] = None,
) -> MdtMessageListResponse:
    with _translate_mdt_errors():
        return service.list_doctor_messages(
            doctor_id,
            consultation_id,
            page=page,
            page_size=page_size,
            after_sequence_no=after_sequence_no,
        )


@router.post(
    "/doctor/mdt-consultations/{consultation_id}/messages",
    response_model=MdtMessageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Send a public MDT message as an accepted doctor",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Doctor role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "MDT consultation is closed or unavailable"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def send_doctor_mdt_message(
    consultation_id: int,
    request: MdtMessageCreateRequest,
    doctor_id: Annotated[int, Depends(get_current_doctor_id)],
    service: Annotated[
        MdtMessageService,
        Depends(get_mdt_message_service),
    ],
) -> MdtMessageRead:
    with _translate_mdt_errors():
        return service.send_doctor_message(
            doctor_id,
            consultation_id,
            request,
        )


@router.get(
    "/mdt-consultations/{consultation_id}/messages",
    response_model=MdtMessageListResponse,
    summary="List public MDT messages visible to the current patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Persisted MDT state is invalid"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def list_patient_mdt_messages(
    consultation_id: int,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtMessageService,
        Depends(get_mdt_message_service),
    ],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
    after_sequence_no: Annotated[
        int | None,
        Query(alias="afterSequenceNo", ge=0),
    ] = None,
) -> MdtMessageListResponse:
    with _translate_mdt_errors():
        return service.list_patient_messages(
            patient_id,
            consultation_id,
            page=page,
            page_size=page_size,
            after_sequence_no=after_sequence_no,
        )


@router.post(
    "/mdt-consultations/{consultation_id}/messages",
    response_model=MdtMessageRead,
    status_code=status.HTTP_201_CREATED,
    summary="Send a public MDT message as the patient",
    responses={
        401: {"description": "Not authenticated"},
        403: {"description": "Patient role is required"},
        404: {"description": "MDT consultation was not found"},
        409: {"description": "Patient cannot send messages in the current state"},
        503: {"description": "MDT persistence service is unavailable"},
    },
)
def send_patient_mdt_message(
    consultation_id: int,
    request: MdtMessageCreateRequest,
    patient_id: Annotated[int, Depends(get_current_patient_id)],
    service: Annotated[
        MdtMessageService,
        Depends(get_mdt_message_service),
    ],
) -> MdtMessageRead:
    with _translate_mdt_errors():
        return service.send_patient_message(
            patient_id,
            consultation_id,
            request,
        )
