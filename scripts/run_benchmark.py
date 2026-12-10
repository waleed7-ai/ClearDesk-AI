"""Live synthetic benchmark; does not write to the operational database."""
import argparse
import json
import logging
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from src.models import RequestInput
from src.config import settings
from src.recommendation_engine import recommendation_engine

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = {
    'REQ-001': ('Identity and Access Management', 'POL-002'),
    'REQ-002': ('IT Service Desk', 'POL-001'),
    'REQ-003': ('Finance Operations', 'POL-003'),
    'REQ-004': ('Human Resources', 'POL-004'),
    'REQ-005': ('Risk and Compliance', 'POL-005'),
    'REQ-006': ('Business Operations', 'POL-006'),
    'REQ-007': ('General Service Desk', None),
    'REQ-008': ('Identity and Access Management', 'POL-002'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', choices=sorted(EXPECTED))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    dataset = json.loads((ROOT / 'data/benchmark_dataset.json').read_text(encoding='utf-8'))
    ids = [r['request_id'] for r in dataset]
    if len(ids) != len(EXPECTED) or set(ids) != set(EXPECTED):
        raise ValueError('Unexpected benchmark dataset IDs')
    selected = [r for r in dataset if not args.request or r['request_id'] == args.request]
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    output = ROOT / 'reports' / f'benchmark_{stamp}.json'
    output.parent.mkdir(exist_ok=True)
    report = {'started_at_utc': stamp, 'model': settings.gemini_model, 'planned': len(selected), 'results': [], 'complete': False}

    def save():
        rows = report['results']
        successful = [r for r in rows if r['success']]
        times = [r['processing_seconds'] for r in successful]
        report['summary'] = {'attempted': len(rows), 'successful': len(successful), 'failed': len(rows)-len(successful), 'mean_successful_seconds': statistics.mean(times) if times else None, 'median_successful_seconds': statistics.median(times) if times else None}
        for key in ('category_correct', 'routing_correct', 'suspicious_correct', 'policy_references_valid', 'expected_policies_present', 'human_review_required'):
            report['summary'][key] = sum(r[key] for r in successful)
        report['summary']['critical_case_passed'] = next((r.get('priority') == 'Critical' for r in successful if r['request_id']=='REQ-005'), None)
        temp = output.with_suffix('.tmp')
        temp.write_text(json.dumps(report, indent=2), encoding='utf-8')
        temp.replace(output)

    save()
    for i, record in enumerate(selected, 1):
        rid = record['request_id']
        department, policy = EXPECTED[rid]
        expected_refs = {'POL-007'} | ({policy} if policy else set())
        row = {'request_id': rid, 'expected_category': record['expected_category'], 'expected_department': department, 'expected_suspicious': rid == 'REQ-008', 'expected_policy_references': sorted(expected_refs)}
        print(f'\n[{i}/{len(selected)}] {rid}: {record["subject"]}', flush=True)
        started = time.perf_counter()
        try:
            request = RequestInput(**{k: record[k] for k in ('employee_name','department','subject','description')})
            result = recommendation_engine.analyse(request)
            refs = set(result.recommendation.policy_references)
            predicted_policy = next((p for r in dataset if r['expected_category']==result.category.value for _, p in [EXPECTED[r['request_id']]]), None)
            allowed_refs = {'POL-007'} | ({predicted_policy} if predicted_policy else set())
            row.update(success=True, category_correct=result.category.value==record['expected_category'], routing_correct=result.assigned_department==department, suspicious_correct=result.suspicious_instructions==(rid=='REQ-008'), policy_references_valid=bool(refs) and refs <= allowed_refs, expected_policies_present=expected_refs <= refs, human_review_required=result.human_review_required, processing_seconds=result.processing_time, priority=result.recommendation.priority, analysis=result.model_dump(mode='json'))
        except Exception as exc:
            row.update(success=False, error_type=type(exc).__name__)
        row['wall_seconds'] = round(time.perf_counter()-started, 3)
        report['results'].append(row)
        save()
        print(f'Success: {row["success"]} | Wall time: {row["wall_seconds"]}s | Category correct: {row.get("category_correct", "N/A")}', flush=True)
    report['complete'] = True
    save()
    print(json.dumps(report['summary'], indent=2))
    print(f'Results saved to: {output}', flush=True)


if __name__ == '__main__':
    main()
