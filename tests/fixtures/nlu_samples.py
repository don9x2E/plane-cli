"""Test fixtures and sample data for Plane CLI tests."""

from datetime import datetime, date
from typing import Any

# Sample Korean natural language queries for NLU testing
KOREAN_NLU_SAMPLES = [
    # LIST_WORK_ITEMS
    {
        "input": "나에게 할당된 모든 work-items 보여줘",
        "expected_intent": "list_work_items",
        "expected_entities": {"assignee": "me"},
    },
    {
        "input": "Todo 상태인 아이템들 보여줘",
        "expected_intent": "list_work_items",
        "expected_entities": {"state_from": "Todo"},
    },
    {
        "input": "우선순위 높은 버그들 찾아줘",
        "expected_intent": "list_work_items",
        "expected_entities": {"priority": "high", "item_type": "bug"},
    },
    {
        "input": "이번 주에 만든 작업들 조회",
        "expected_intent": "list_work_items",
        "expected_entities": {"date_range": "this_week"},
    },
    # MOVE_WORK_ITEM
    {
        "input": "PROJ-123을 In Progress로 옮겨줘",
        "expected_intent": "move_work_item",
        "expected_entities": {"work_item": {"sequence_id": "PROJ-123"}, "state_to": "In Progress"},
    },
    {
        "input": "그 카드 Done으로 변경해줘",
        "expected_intent": "move_work_item",
        "expected_entities": {"work_item": {"reference": "last_focus"}, "state_to": "Done"},
    },
    {
        "input": "Todo -> In Progress",
        "expected_intent": "move_work_item",
        "expected_entities": {"state_from": "Todo", "state_to": "In Progress"},
    },
    # CREATE_WORK_ITEM
    {
        "input": "신규 VOC 'HVV 고객사 생산 카운트 불일치' 추가해줘",
        "expected_intent": "create_work_item",
        "expected_entities": {"item_type": "voc", "title": "HVV 고객사 생산 카운트 불일치"},
    },
    {
        "input": "버그 '로그인 오류' 만들어줘",
        "expected_intent": "create_work_item",
        "expected_entities": {"item_type": "bug", "title": "로그인 오류"},
    },
    {
        "input": "우선순위 높은 태스크 'API 리팩토링' 추가",
        "expected_intent": "create_work_item",
        "expected_entities": {"item_type": "task", "title": "API 리팩토링", "priority": "high"},
    },
    # DELETE_WORK_ITEM
    {
        "input": "PROJ-456 삭제해줘",
        "expected_intent": "delete_work_item",
        "expected_entities": {"work_item": {"sequence_id": "PROJ-456"}},
        "needs_confirmation": True,
    },
    {
        "input": "그거 삭제",
        "expected_intent": "delete_work_item",
        "expected_entities": {"work_item": {"reference": "last_focus"}},
        "needs_confirmation": True,
    },
    # LIST_COMMENTS
    {
        "input": "PROJ-789 코멘트들 알려줘",
        "expected_intent": "list_comments",
        "expected_entities": {"work_item": {"sequence_id": "PROJ-789"}},
    },
    {
        "input": "방금 본 카드의 코멘트 보여줘",
        "expected_intent": "list_comments",
        "expected_entities": {"work_item": {"reference": "last_focus"}},
    },
    # GENERATE_DAILY_REPORT
    {
        "input": "Daily Report 작성해줘",
        "expected_intent": "generate_daily_report",
        "expected_entities": {},
    },
    {
        "input": "내 일일 보고서 만들어줘",
        "expected_intent": "generate_daily_report",
        "expected_entities": {"report_scope": "me"},
    },
    # GENERATE_WEEKLY_REPORT
    {
        "input": "Weekly Report 작성해줘",
        "expected_intent": "generate_weekly_report",
        "expected_entities": {},
    },
    {
        "input": "이번 주 리포트 생성",
        "expected_intent": "generate_weekly_report",
        "expected_entities": {"date_range": "this_week"},
    },
    # SEARCH_WORK_ITEMS
    {
        "input": "로그인 관련 이슈 검색해줘",
        "expected_intent": "search_work_items",
        "expected_entities": {"search_query": "로그인"},
    },
    # VIEW_WORK_ITEM
    {
        "input": "PROJ-111 상세 정보 보여줘",
        "expected_intent": "view_work_item",
        "expected_entities": {"work_item": {"sequence_id": "PROJ-111"}},
    },
]


# Sample Plane API responses for mocking
SAMPLE_WORK_ITEM = {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "sequence_id": "PROJ-123",
    "name": "로그인 페이지 수정",
    "description_html": "<p>로그인 페이지 UI 개선</p>",
    "state": {
        "id": "state-uuid-1",
        "name": "Todo",
        "color": "#gray",
        "group": "backlog",
    },
    "priority": "high",
    "assignees": [
        {
            "id": "user-uuid-1",
            "display_name": "홍길동",
            "email": "hong@example.com",
        }
    ],
    "labels": [
        {
            "id": "label-uuid-1",
            "name": "Frontend",
            "color": "#blue",
        }
    ],
    "created_at": "2024-01-15T10:30:00Z",
    "updated_at": "2024-01-15T14:20:00Z",
}

SAMPLE_PROJECT = {
    "id": "project-uuid-1",
    "name": "웹 서비스 개발",
    "identifier": "PROJ",
    "description": "메인 웹 서비스 개발 프로젝트",
    "network": 2,
}

SAMPLE_USER = {
    "id": "user-uuid-1",
    "email": "hong@example.com",
    "display_name": "홍길동",
    "first_name": "길동",
    "last_name": "홍",
    "avatar_url": "https://example.com/avatar.png",
    "role": 20,
}

SAMPLE_STATE = {
    "id": "state-uuid-1",
    "name": "Todo",
    "color": "#gray",
    "group": "backlog",
    "default": True,
}

SAMPLE_COMMENT = {
    "id": "comment-uuid-1",
    "comment_html": "<p>확인했습니다.</p>",
    "created_at": "2024-01-15T11:00:00Z",
    "actor": SAMPLE_USER,
    "access": "INTERNAL",
}


# Expected parsed entities for testing
EXPECTED_ENTITY_RESOLUTIONS = {
    "me": "user-uuid-1",  # Should resolve to current user's ID
    "Todo": "state-uuid-todo",
    "In Progress": "state-uuid-in-progress",
    "Done": "state-uuid-done",
    "high": "high",
    "urgent": "urgent",
    "today": (date.today(), date.today()),
    "yesterday": None,  # Computed dynamically
    "this_week": None,  # Computed dynamically
    "last_week": None,  # Computed dynamically
}
