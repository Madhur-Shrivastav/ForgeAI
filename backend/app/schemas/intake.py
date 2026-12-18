from pydantic import BaseModel, Field


class IntakeStartResponse(BaseModel):
    factory_run_id: str
    status: str
    questions_asked: int
    max_questions: int
    next_question: str | None = None
    message: str


class IntakeAnswer(BaseModel):
    answer: str = Field(min_length=1, max_length=4000)


class IntakeAnswerResponse(BaseModel):
    factory_run_id: str
    status: str
    questions_asked: int
    max_questions: int
    next_question: str | None = None
    requirements: dict | None = None
    message: str
