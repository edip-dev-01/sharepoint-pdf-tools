"""Synthetic-only local entrypoint; deliberately refuses untrusted operation."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile
from .policy import Operation, PolicyMetadata, plan


def convert(source: Path, output_directory: Path, operation: Operation,
            metadata: PolicyMetadata, *, synthetic_only=False,
            convert_attachments=False) -> dict:
    if synthetic_only is not True:
        return {'status': 'blocked', 'code': 'untrusted_isolation_unavailable'}
    decision = plan(metadata, operation)
    if not decision.allowed:
        return {'status': 'blocked', 'code': 'policy_denied', 'reasons': list(decision.reasons)}
    if convert_attachments:
        return {'status': 'blocked', 'code': 'attachment_conversion_not_implemented'}
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 4 * 1024 * 1024:
        return {'status': 'blocked', 'code': 'input_limit_or_type'}
    if operation == Operation.GREYSCALE and source.suffix.lower() != '.pdf':
        return {'status': 'blocked', 'code': 'unsupported_format'}
    if operation == Operation.PDF and source.suffix.lower() not in {'.docx', '.xlsx', '.pptx', '.msg'}:
        return {'status': 'blocked', 'code': 'unsupported_format'}
    # Office launches descendants: without a verified job object/container, do
    # not run it via this public entrypoint even for synthetic input.
    if source.suffix.lower() in {'.docx', '.xlsx', '.pptx'}:
        return {'status': 'blocked', 'code': 'office_containment_unavailable'}
    if output_directory.exists():
        return {'status': 'blocked', 'code': 'destination_exists'}
    with tempfile.TemporaryDirectory(prefix='pdf-fixture-') as tmp:
        root = Path(tmp)
        snapshot = root / ('input' + source.suffix.lower())
        with source.open('rb') as stream:
            data = stream.read(4 * 1024 * 1024 + 1)
        if len(data) > 4 * 1024 * 1024:
            return {'status': 'blocked', 'code': 'input_limit_or_type'}
        snapshot.write_bytes(data)
        result = root / 'derivative.pdf'
        try:
            process = subprocess.run([sys.executable, '-m', 'sharepoint_pdf_tools.worker',
                                      operation.value, str(snapshot), str(result)],
                                     shell=False, timeout=30, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
            if process.returncode or not result.is_file() or result.stat().st_size > 16 * 1024 * 1024:
                return {'status': 'failed', 'code': 'conversion_refused_or_failed'}
            # Atomic directory reservation; originals never opened for writing.
            output_directory.mkdir()
            with (output_directory / 'derivative.pdf').open('xb') as target:
                target.write(result.read_bytes())
        except subprocess.TimeoutExpired:
            return {'status': 'failed', 'code': 'timeout'}
        except OSError:
            return {'status': 'failed', 'code': 'io_or_destination_conflict'}
    return {'status': 'converted_synthetic', 'code': 'derivative_created',
            'warnings': ['not_authorized_for_real_documents', 'fidelity_review_required']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=['pdf', 'greyscale'])
    parser.add_argument('source', type=Path)
    parser.add_argument('output_directory', type=Path)
    parser.add_argument('--synthetic-only', action='store_true')
    parser.add_argument('--policy', type=Path, required=True, help='Synthetic metadata JSON, NOT authorization')
    args = parser.parse_args()
    try:
        metadata = PolicyMetadata(**json.loads(args.policy.read_text()))
        outcome = convert(args.source, args.output_directory, Operation(args.operation),
                          metadata, synthetic_only=args.synthetic_only)
    except Exception:
        outcome = {'status': 'blocked', 'code': 'invalid_request'}
    print(json.dumps(outcome))
    return 0 if outcome['status'] == 'converted_synthetic' else 1


if __name__ == '__main__':
    sys.exit(main())
