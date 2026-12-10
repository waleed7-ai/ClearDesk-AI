from enum import Enum

from pydantic import BaseModel, Field, ConfigDict


class RequestCategory(str, Enum):
    IT_SUPPORT = "IT Support"
    ACCESS_MANAGEMENT = "Access Management"
    FINANCE = "Finance"
    HUMAN_RESOURCES = "Human Resources"
    COMPLIANCE = "Compliance"
    OPERATIONS = "Operations"
    OTHER = "Other"


class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class CaseStatus(str, Enum):
    SUBMITTED = "Submitted"
    PROCESSING = "Processing"
    PENDING_REVIEW = "Pending Review"
    INFORMATION_REQUIRED = "Information Required"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    COMPLETED = "Completed"
    FAILED = "Failed"


class ReviewAction(str, Enum):
    APPROVE = "Approve"
    REJECT = "Reject"
    REQUEST_INFORMATION = "Request Information"
    REASSIGN = "Reassign"


class RequestInput(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    employee_name: str = Field(
        min_length=2,
        max_length=100
    )

    department: str = Field(
        min_length=2,
        max_length=100
    )

    subject: str = Field(
        min_length=5,
        max_length=200
    )

    description: str = Field(
        min_length=10,
        max_length=30000
    )

    document_name: str | None = None


class AIAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: RequestCategory
    priority: Priority

    summary: str = Field(min_length=1)

    extracted_information: list[str] = Field(
        default_factory=list
    )

    missing_information: list[str] = Field(
        default_factory=list
    )

    risk_flags: list[str] = Field(
        default_factory=list
    )

    recommended_action: str = Field(
        min_length=1
    )

    suggested_department: str = Field(
        min_length=1
    )

    draft_response: str = Field(
        min_length=1
    )


class HumanReview(BaseModel):
    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    reviewer_name: str = Field(
        min_length=2,
        max_length=100
    )

    action: ReviewAction

    comments: str = Field(
        min_length=3,
        max_length=2000
    )

    assigned_department: str | None = None

class AdditionalInformation(BaseModel):

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid"
    )

    submitted_by: str = Field(
        min_length=2,
        max_length=100
    )

    information: str = Field(
        min_length=10,
        max_length=5000
    )

# Deliberately narrow supported verification requirement for this prototype.
MANAGER_VERIFICATION = "Formal independent verification of line manager approval"

class VerificationEvidence(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    evidence_reference: str = Field(min_length=5, max_length=200)
    justification: str = Field(min_length=20, max_length=2000)
    simulated: bool = Field(default=True)
