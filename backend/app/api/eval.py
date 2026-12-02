from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from ..deps import current_user
from ..errors import err
from ..services import audit, evaluation

router = APIRouter(tags=["eval"])


def evaluator(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin" and not user.get("is_evaluator"):
        raise err(403, "forbidden", "Running evaluations needs an administrator or evaluator account.")
    return user


class RunBody(BaseModel):
    path: Optional[str] = None
    with_answers: bool = False


class LabelBody(BaseModel):
    question: str
    faithful: Optional[int] = Field(default=None, ge=0, le=1)
    citation_correct: Optional[int] = Field(default=None, ge=0, le=1)


@router.post("/eval/run", status_code=202)
def run(b: RunBody = RunBody(), user: dict = Depends(evaluator)):
    try: rid = evaluation.start_run(b.path, b.with_answers)
    except ValueError as e: raise err(400, "bad_eval_set", str(e))
    except RuntimeError as e: raise err(409, "busy", str(e))
    audit.log(user, "eval_run", rid)
    return {"run_id": rid, "status": "running"}


@router.get("/eval/results")
def results(user: dict = Depends(evaluator)): return evaluation.results()


@router.post("/eval/label")
def label(b: LabelBody, user: dict = Depends(evaluator)):
    evaluation.save_label(b.question, b.faithful, b.citation_correct, user["username"])
    return {"ok": True, **evaluation.label_metrics()}
