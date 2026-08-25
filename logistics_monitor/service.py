from fastapi import FastAPI, HTTPException

from .infrai_client import InfraiClient, InfraiError
from .job_visibility import JobResult, ScheduledJobRequest, inspect_and_capture


service = FastAPI(title="Scheduled logistics job visibility")


@service.post("/jobs/check", response_model=JobResult)
def check_job(request: ScheduledJobRequest) -> JobResult:
    try:
        return inspect_and_capture(request, InfraiClient())
    except InfraiError as error:
        status = error.status_code if 400 <= error.status_code < 500 else 502
        raise HTTPException(status_code=status, detail=error.details) from error

