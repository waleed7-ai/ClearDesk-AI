import argparse
import json
from pathlib import Path

from src.models import RequestInput

from src.recommendation_engine import (
    recommendation_engine
)


BASE_DIR = Path(__file__).resolve().parent.parent

DATASET_PATH = (
    BASE_DIR / "data" / "benchmark_dataset.json"
)


def main():

    parser = argparse.ArgumentParser(
        description="ClearDesk AI pipeline demonstration"
    )

    parser.add_argument(
        "--request",
        default="REQ-001",
        help="Synthetic request ID"
    )

    args = parser.parse_args()

    dataset = json.loads(
        DATASET_PATH.read_text(
            encoding="utf-8"
        )
    )

    record = next(
        (
            item for item in dataset
            if item["request_id"] == args.request
        ),
        None
    )

    if record is None:

        parser.error(
            f"Unknown request ID: {args.request}"
        )

    request = RequestInput(
        employee_name=record["employee_name"],
        department=record["department"],
        subject=record["subject"],
        description=record["description"]
    )

    print("\nClearDesk AI — Live AI Demonstration")
    print("=" * 50)

    print(f"Request: {record['request_id']}")
    print(f"Subject: {record['subject']}")
    print(
        f"Expected category: "
        f"{record['expected_category']}"
    )

    print("\nAnalysing request...\n")

    result = recommendation_engine.analyse(
        request
    )

    print(
        result.model_dump_json(indent=2)
    )

    correct = (
        result.category.value
        == record["expected_category"]
    )

    print("\n" + "=" * 50)

    print(
        f"Classification correct: {correct}"
    )

    print(
        f"Processing time: "
        f"{result.processing_time:.3f} seconds"
    )

    print(
        f"Human review required: "
        f"{result.human_review_required}"
    )


if __name__ == "__main__":
    main()