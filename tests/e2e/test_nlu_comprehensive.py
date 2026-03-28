# pyright: reportMissingImports=false
from __future__ import annotations

import pytest

from plane_cli.core.models import SessionContext
from plane_cli.nlu.engine import MockNLUEngine
from plane_cli.nlu.schemas import Intent


@pytest.fixture
def engine() -> MockNLUEngine:
    return MockNLUEngine()


@pytest.fixture
def rich_context() -> SessionContext:
    return SessionContext(
        current_workspace="test-workspace",
        current_project="test-project",
        last_focus_id="item-uuid-999",
        last_list=[
            {"id": "item-uuid-101", "sequence_id": "PROJ-101", "title": "첫 번째"},
            {"id": "item-uuid-102", "sequence_id": "PROJ-102", "title": "두 번째"},
            {"id": "item-uuid-103", "sequence_id": "PROJ-103", "title": "세 번째"},
        ],
    )


def _assert_work_item(
    result, *, sequence_id: str | None = None, reference: str | None = None
) -> None:
    assert result.entities.work_item is not None
    if sequence_id is not None:
        assert result.entities.work_item.sequence_id == sequence_id
    if reference is not None:
        assert result.entities.work_item.reference == reference


@pytest.mark.parametrize(
    "query,entity_assertions",
    [
        ("나에게 할당된 모든 work-items 보여줘", {"assignee": "me"}),
        ("내 작업 목록", {"assignee": "me"}),
        ("Todo 상태인 아이템들", {"state_from": "Todo"}),
        ("우선순위 높은 버그들 찾아줘", {"priority": "high", "item_type": "bug"}),
        ("이번 주에 만든 작업들", {"date_range": "this_week"}),
        ("지난주에 완료한 것들", {"date_range": "last_week", "state_from": "Done"}),
        ("홍길동 담당인 이슈들", {"assignee": "홍길동", "item_type": "task"}),
        ("진행중인 모든 카드", {"state_from": "In Progress"}),
        ("내게 할당됐고 Todo인 것들", {"assignee": "me", "state_from": "Todo"}),
        ("작업 목록 조회", {}),
        ("워크아이템 목록 보여줘", {}),
        ("워크 아이템 리스트 보여주세요", {}),
    ],
)
def test_list_work_items_cases(
    engine: MockNLUEngine,
    rich_context: SessionContext,
    query: str,
    entity_assertions: dict[str, str],
) -> None:
    result = engine.process(query, rich_context)

    assert result.intent == Intent.LIST_WORK_ITEMS
    assert result.confidence >= 0.80
    for field, expected in entity_assertions.items():
        assert getattr(result.entities, field) == expected


@pytest.mark.parametrize(
    "query,expected_sequence,expected_reference,expected_state_to,min_confidence",
    [
        ("PROJ-123을 In Progress로 옮겨줘", "PROJ-123", None, "In Progress", 0.80),
        ("그 카드 Done으로 변경", None, "last_focus", "Done", 0.80),
        ("Todo -> Done", None, None, "Done", 0.60),
        ("이거 진행중으로", None, "last_focus", "In Progress", 0.80),
        ("PROJ-456 상태 변경해줘 In Progress로", "PROJ-456", None, "In Progress", 0.80),
        ("방금 본 거 완료로", None, "last_focus", "Done", 0.80),
        ("첫 번째 카드 진행중으로 옮겨", "PROJ-101", None, "In Progress", 0.80),
        ("세 번째 아이템 Done으로", "PROJ-103", None, "Done", 0.80),
        ("PROJ-111을 진행 중으로 이동해줘", "PROJ-111", None, "In Progress", 0.80),
        ("PROJ-222 상태를 완료로 바꿔", "PROJ-222", None, "Done", 0.80),
        ("그거 Todo로 변경해줘", None, "last_focus", "Todo", 0.80),
        ("이 카드 취소로 변경", None, "last_focus", "Cancelled", 0.80),
    ],
)
def test_move_work_item_cases(
    engine: MockNLUEngine,
    rich_context: SessionContext,
    query: str,
    expected_sequence: str | None,
    expected_reference: str | None,
    expected_state_to: str,
    min_confidence: float,
) -> None:
    result = engine.process(query, rich_context)

    assert result.intent == Intent.MOVE_WORK_ITEM
    assert result.entities.state_to == expected_state_to
    if expected_sequence:
        _assert_work_item(result, sequence_id=expected_sequence)
    elif expected_reference:
        _assert_work_item(result, reference=expected_reference)
    assert result.confidence >= min_confidence


@pytest.mark.parametrize(
    "query,expected_type,expected_title,expected_priority",
    [
        ("신규 VOC '로그인 오류' 추가해줘", "voc", "로그인 오류", None),
        ("버그 만들어줘 'API 500 에러'", "bug", "API 500 에러", None),
        ("새 태스크 '문서 작성'", "task", "문서 작성", None),
        ("기능 추가 '다크모드'", "feature", "다크모드", None),
        ("긴급 버그 '시스템 다운' 생성", "bug", "시스템 다운", "urgent"),
        ("우선순위 높은 태스크 '리팩토링'", "task", "리팩토링", "high"),
        ("VOC '고객 요청사항' 신규 등록", "voc", "고객 요청사항", None),
        ("이슈 '빌드 실패' 생성", "task", "빌드 실패", None),
        ("버그 '로그인 버튼 클릭 안됨' 생성해줘", "bug", "로그인 버튼 클릭 안됨", None),
        ("태스크 '테스트 케이스 작성' 추가", "task", "테스트 케이스 작성", None),
    ],
)
def test_create_work_item_cases(
    engine: MockNLUEngine,
    rich_context: SessionContext,
    query: str,
    expected_type: str,
    expected_title: str,
    expected_priority: str | None,
) -> None:
    result = engine.process(query, rich_context)

    assert result.intent == Intent.CREATE_WORK_ITEM
    assert result.entities.item_type == expected_type
    assert result.entities.title == expected_title
    assert result.entities.priority == expected_priority
    assert result.confidence >= 0.80


@pytest.mark.parametrize(
    "query,expected_sequence,expected_reference",
    [
        ("PROJ-123 삭제해줘", "PROJ-123", None),
        ("그거 삭제", None, "last_focus"),
        ("방금 본 카드 지워줘", None, "last_focus"),
        ("이거 제거해줘", None, "last_focus"),
        ("PROJ-456 없애줘", "PROJ-456", None),
        ("PROJ-777 삭제해죠", "PROJ-777", None),
    ],
)
def test_delete_work_item_cases(
    engine: MockNLUEngine,
    rich_context: SessionContext,
    query: str,
    expected_sequence: str | None,
    expected_reference: str | None,
) -> None:
    result = engine.process(query, rich_context)

    assert result.intent == Intent.DELETE_WORK_ITEM
    assert result.needs_confirmation is True
    if expected_sequence:
        _assert_work_item(result, sequence_id=expected_sequence)
    if expected_reference:
        _assert_work_item(result, reference=expected_reference)
    assert result.confidence >= 0.80


@pytest.mark.parametrize(
    "query,expected_sequence,expected_reference",
    [
        ("PROJ-123 코멘트 보여줘", "PROJ-123", None),
        ("그 카드 댓글들", None, "last_focus"),
        ("방금 본 거 코멘트들 알려줘", None, "last_focus"),
        ("이슈 댓글 조회", None, None),
        ("PROJ-555 의견 보여줘", "PROJ-555", None),
    ],
)
def test_list_comments_cases(
    engine: MockNLUEngine,
    rich_context: SessionContext,
    query: str,
    expected_sequence: str | None,
    expected_reference: str | None,
) -> None:
    result = engine.process(query, rich_context)

    assert result.intent == Intent.LIST_COMMENTS
    if expected_sequence:
        _assert_work_item(result, sequence_id=expected_sequence)
    if expected_reference:
        _assert_work_item(result, reference=expected_reference)
    if not expected_sequence and not expected_reference:
        assert "work_item" in result.missing_fields
        assert result.clarification_message is not None
    assert result.confidence >= 0.60


@pytest.mark.parametrize(
    "query,expected_intent",
    [
        ("Daily Report 작성해줘", Intent.GENERATE_DAILY_REPORT),
        ("오늘 한 일 정리", Intent.GENERATE_DAILY_REPORT),
        ("주간 보고서 만들어", Intent.GENERATE_WEEKLY_REPORT),
        ("Weekly Report 생성", Intent.GENERATE_WEEKLY_REPORT),
        ("이번 주 리포트", Intent.GENERATE_WEEKLY_REPORT),
        ("오늘 업무 리포트 부탁해", Intent.GENERATE_DAILY_REPORT),
    ],
)
def test_report_cases(
    engine: MockNLUEngine,
    rich_context: SessionContext,
    query: str,
    expected_intent: Intent,
) -> None:
    result = engine.process(query, rich_context)

    assert result.intent == expected_intent
    assert result.confidence >= 0.95


@pytest.mark.parametrize(
    "query,context,expected_intent,expected_confidence,expect_clarification",
    [
        ("", SessionContext(), Intent.CLARIFY, 0.30, True),
        ("...", SessionContext(), Intent.CLARIFY, 0.30, True),
        ("그거", SessionContext(), Intent.CLARIFY, 0.60, True),
        ("옮겨줘", SessionContext(), Intent.MOVE_WORK_ITEM, 0.60, True),
        ("삭제", SessionContext(), Intent.DELETE_WORK_ITEM, 0.60, True),
        ("PROJ-ABC", SessionContext(), Intent.CLARIFY, 0.60, True),
        ("어제 내일 모레", SessionContext(), Intent.CLARIFY, 0.60, True),
        ("버그", SessionContext(), Intent.CLARIFY, 0.60, True),
        ("도와줘", SessionContext(), Intent.HELP, 0.95, False),
        ("로그인 버그", SessionContext(), Intent.CLARIFY, 0.60, True),
        ("그거", SessionContext(last_focus_id="item-uuid-1"), Intent.CLARIFY, 0.60, True),
        (
            "삭제해죠",
            SessionContext(last_focus_id="item-uuid-1"),
            Intent.DELETE_WORK_ITEM,
            0.80,
            False,
        ),
    ],
)
def test_edge_cases(
    engine: MockNLUEngine,
    query: str,
    context: SessionContext,
    expected_intent: Intent,
    expected_confidence: float,
    expect_clarification: bool,
) -> None:
    result = engine.process(query, context)

    assert result.intent == expected_intent
    assert result.confidence == pytest.approx(expected_confidence, abs=1e-6)
    if expect_clarification:
        assert result.clarification_message is not None


def test_confidence_levels_exact_fuzzy_partial_none(
    engine: MockNLUEngine, rich_context: SessionContext
) -> None:
    exact = engine.process("작업 목록 조회", rich_context)
    fuzzy = engine.process("워크아이템 목록 보여줘", rich_context)
    partial = engine.process("옮겨줘", SessionContext())
    no_match = engine.process("????", SessionContext())

    assert exact.confidence == pytest.approx(0.95, abs=1e-6)
    assert fuzzy.confidence == pytest.approx(0.80, abs=1e-6)
    assert partial.confidence == pytest.approx(0.60, abs=1e-6)
    assert no_match.confidence == pytest.approx(0.30, abs=1e-6)
