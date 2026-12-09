import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.config import settings
from src.models import RequestCategory


class PolicyRetrievalError(Exception):
    """Raised when the policy library cannot be loaded."""


class Policy(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    policy_id: str = Field(
        pattern=r"^POL-\d{3}$"
    )

    title: str = Field(min_length=1)

    category: RequestCategory | Literal["All"]

    department: str = Field(min_length=1)

    required_information: list[str]

    rules: list[str] = Field(min_length=1)


class PolicyRetriever:

    def __init__(self, policies_dir=None):

        self.policies_dir = Path(
            policies_dir
            if policies_dir is not None
            else settings.policies_dir
        )

    def load_policies(self) -> list[Policy]:

        if not self.policies_dir.is_dir():
            raise PolicyRetrievalError(
                "Policy directory does not exist."
            )

        policies = []
        seen_ids = set()

        files = sorted(
            self.policies_dir.glob("*.json")
        )

        if not files:
            raise PolicyRetrievalError(
                "No policy files were found."
            )

        for path in files:

            try:
                content = path.read_text(
                    encoding="utf-8"
                )

                policy = Policy.model_validate_json(
                    content
                )

            except Exception as error:
                raise PolicyRetrievalError(
                    f"Invalid policy file: {path.name}"
                ) from error

            if policy.policy_id in seen_ids:
                raise PolicyRetrievalError(
                    f"Duplicate policy ID: "
                    f"{policy.policy_id}"
                )

            seen_ids.add(policy.policy_id)
            policies.append(policy)

        return policies

    def retrieve(
        self,
        category: RequestCategory
    ) -> list[Policy]:

        category = RequestCategory(category)

        policies = self.load_policies()

        relevant = [
            policy
            for policy in policies
            if policy.category == category
            or policy.category == "All"
        ]

        if not any(
            policy.category == "All"
            for policy in relevant
        ):
            raise PolicyRetrievalError(
                "Mandatory governance policy is missing."
            )

        if category != RequestCategory.OTHER:
            if not any(
                policy.category == category
                for policy in relevant
            ):
                raise PolicyRetrievalError(
                    f"No policy found for "
                    f"{category.value}."
                )

        return relevant

    def get_assigned_department(
        self,
        category: RequestCategory,
        policies: list[Policy]
    ) -> str:

        category = RequestCategory(category)

        for policy in policies:
            if policy.category == category:
                return policy.department

        return "General Service Desk"

    @staticmethod
    def format_for_prompt(
        policies: list[Policy]
    ) -> str:

        return json.dumps(
            [
                policy.model_dump(mode="json")
                for policy in policies
            ],
            indent=2,
            ensure_ascii=False
        )


policy_retriever = PolicyRetriever()