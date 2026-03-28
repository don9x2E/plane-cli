#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TARGET_TEST = ROOT / "tests" / "e2e" / "test_nlu_comprehensive.py"
COVERAGE_JSON = ROOT / "coverage_nlu.json"


def run_pytest() -> tuple[int, str, str]:
    command = [
        sys.executable,
        "-m",
        "pytest",
        str(TARGET_TEST),
        "--cov=plane_cli.nlu",
        "--cov-report=term-missing",
        f"--cov-report=json:{COVERAGE_JSON}",
        "-q",
    ]
    process = subprocess.run(
        command,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    return process.returncode, process.stdout, process.stderr


def parse_pass_fail(output: str) -> tuple[int, int]:
    passed = 0
    failed = 0
    summary_match = re.search(r"(\d+)\s+passed", output)
    fail_match = re.search(r"(\d+)\s+failed", output)
    if summary_match:
        passed = int(summary_match.group(1))
    if fail_match:
        failed = int(fail_match.group(1))
    return passed, failed


def failing_patterns(output: str) -> list[str]:
    return re.findall(r"FAILED\s+tests/e2e/test_nlu_comprehensive.py::([^\n]+)", output)


def coverage_summary() -> str:
    if not COVERAGE_JSON.exists():
        return "coverage_nlu.json 파일이 생성되지 않았습니다."

    data = json.loads(COVERAGE_JSON.read_text(encoding="utf-8"))
    totals = data.get("totals", {})
    covered = int(totals.get("covered_lines", 0))
    num_statements = int(totals.get("num_statements", 0))
    percent = float(totals.get("percent_covered", 0.0))
    return f"커버리지: {covered}/{num_statements} lines ({percent:.2f}%)"


def main() -> int:
    print("[NLU] 종합 테스트 실행 시작")
    return_code, stdout, stderr = run_pytest()

    if stdout.strip():
        print("\n=== pytest 출력 ===")
        print(stdout)
    if stderr.strip():
        print("\n=== pytest stderr ===")
        print(stderr)

    passed, failed = parse_pass_fail(stdout)
    total = passed + failed
    pass_rate = (passed / total * 100.0) if total else 0.0

    print("\n=== 요약 ===")
    print(f"총 케이스: {total}")
    print(f"성공: {passed}")
    print(f"실패: {failed}")
    print(f"통과율: {pass_rate:.2f}%")

    failed_cases = failing_patterns(stdout)
    if failed_cases:
        print("\n=== 실패 패턴 ===")
        for item in failed_cases:
            print(f"- {item}")

    print("\n=== 커버리지 ===")
    print(coverage_summary())

    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
