"""Unit tests for NLU Engine."""

import pytest

from plane_cli.nlu.schemas import Intent, SessionInfo
from plane_cli.nlu.engine import MockNLUEngine


class TestIntentClassification:
    @pytest.fixture
    def nlu_engine(self):
        return MockNLUEngine()

    @pytest.mark.parametrize(
        "query,expected_intent",
        [
            ("나에게 할당된 모든 work-items 보여줘", Intent.LIST_WORK_ITEMS),
            ("Todo 상태인 아이템들 조회", Intent.LIST_WORK_ITEMS),
            ("PROJ-123을 In Progress로 옮겨줘", Intent.MOVE_WORK_ITEM),
            ("신규 VOC '테스트' 추가해줘", Intent.CREATE_WORK_ITEM),
            ("PROJ-456 삭제해줘", Intent.DELETE_WORK_ITEM),
            ("Daily Report 작성해줘", Intent.GENERATE_DAILY_REPORT),
            ("Weekly Report 작성해줘", Intent.GENERATE_WEEKLY_REPORT),
            ("PROJ-789 코멘트들 알려줘", Intent.LIST_COMMENTS),
        ],
    )
    def test_intent_classification(self, nlu_engine, query, expected_intent):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process(query, session)
        assert result.intent == expected_intent
        assert result.confidence >= 0.7


class TestEntityExtraction:
    @pytest.fixture
    def nlu_engine(self):
        return MockNLUEngine()

    def test_extract_assignee_me(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("나에게 할당된 work-items 보여줘", session)
        assert result.entities.assignee == "me"

    def test_extract_state_transition(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("Todo -> In Progress로 옮겨줘", session)
        assert result.entities.state_from == "Todo"
        assert result.entities.state_to == "In Progress"

    def test_extract_work_item_in_move(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("PROJ-123을 In Progress로 옮겨줘", session)
        assert result.entities.work_item is not None
        assert result.entities.work_item.sequence_id == "PROJ-123"

    def test_extract_title_in_create(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("신규 VOC '로그인 오류' 추가해줘", session)
        assert result.entities.title == "로그인 오류"
        assert result.entities.item_type == "voc"


class TestReferenceResolution:
    @pytest.fixture
    def nlu_engine(self):
        return MockNLUEngine()

    def test_resolve_last_focus(self, nlu_engine):
        session = SessionInfo(
            session_id="test",
            last_focus_id="item-uuid-123",
            last_focus_sequence_id="PROJ-123",
        )
        result = nlu_engine.process("그거 삭제해줘", session)
        assert result.entities.work_item is not None
        assert result.entities.work_item.reference == "last_focus"


class TestConfirmationFlow:
    @pytest.fixture
    def nlu_engine(self):
        return MockNLUEngine()

    def test_delete_needs_confirmation(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("PROJ-123 삭제해줘", session)
        assert result.needs_confirmation is True

    def test_list_no_confirmation(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("나에게 할당된 work-items 보여줘", session)
        assert result.needs_confirmation is False


class TestClarification:
    @pytest.fixture
    def nlu_engine(self):
        return MockNLUEngine()

    def test_low_confidence_clarification(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("그거 해줘", session)
        assert result.confidence < 0.7 or result.clarification_message is not None

    def test_missing_work_item_clarification(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("삭제해줘", session)
        assert (
            result.intent == Intent.CLARIFY
            or result.clarification_message is not None
            or result.confidence < 0.7
        )


class TestEdgeCases:
    @pytest.fixture
    def nlu_engine(self):
        return MockNLUEngine()

    def test_empty_input(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("", session)
        assert result.intent == Intent.CLARIFY or result.confidence < 0.5

    def test_nonsense_input(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("...", session)
        assert result.intent == Intent.CLARIFY or result.confidence < 0.5

    def test_typo_handling(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("워크아이템 보여줘", session)
        assert result.intent == Intent.LIST_WORK_ITEMS

    def test_incomplete_sentence(self, nlu_engine):
        session = SessionInfo(session_id="test")
        result = nlu_engine.process("버그", session)
        assert result.intent == Intent.CLARIFY or result.clarification_message is not None
