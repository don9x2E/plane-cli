# Plane CLI

Plane 프로젝트 관리 툴을 위한 CLI (한국어 자연어 지원)

---

## 목차

- [기능](#기능)
- [설치](#설치)
- [빠른 시작](#빠른-시작)
- [자연어 명령어](#자연어-명령어)
- [결정적 명령어](#결정적-명령어)
- [설정](#설정)
- [배포](#배포)
- [아키텍처](#아키텍처)
- [개발](#개발)

---

## 기능

| 기능 | 설명 |
|------|------|
| 🇰🇷 **한국어 자연어** | "나에게 할당된 work-items 보여줘" |
| 🔧 **결정적 명령어** | `plane issue list --assignee me` |
| 💬 **대화형 모드** | `plane chat`으로 멀티턴 대화 |
| 📊 **리포트 생성** | Daily/Weekly Report 자동 작성 |
| 🔐 **안전한 인증** | OS 키링 또는 환경변수 |
| 🐳 **Docker 배포** | Synology NAS 지원 |
| 📦 **Windows exe** | 단일 실행 파일 |

---

## 설치

### 방법 1: pip 설치

```bash
pip install plane-cli
```

### 방법 2: 소스에서 설치

```bash
git clone https://github.com/your-org/plane-cli.git
cd plane-cli
pip install -e .
```

### 방법 3: Docker

```bash
docker build -t plane-cli .
docker run -it plane-cli --help
```

---

## 빠른 시작

### 1. 인증 설정

```bash
plane auth login \
  --host https://your-plane.example.com \
  --api-key YOUR_API_KEY \
  --workspace your-workspace
```

### 2. 자연어로 조회

```bash
plane ask "나에게 할당된 모든 work-items 보여줘"
```

### 3. 대화형 모드

```bash
plane chat
```

---

## 자연어 명령어

### 지원하는 의도 (Intent)

| 의도 | 설명 | 예시 |
|------|------|------|
| `list_work_items` | 작업 항목 조회 | "나에게 할당된 work-items 보여줘" |
| `view_work_item` | 상세 조회 | "PROJ-123 상세 보여줘" |
| `move_work_item` | 상태 변경 | "PROJ-123을 In Progress로 옮겨줘" |
| `create_work_item` | 항목 생성 | "신규 VOC '로그인 오류' 추가해줘" |
| `delete_work_item` | 항목 삭제 | "PROJ-456 삭제해줘" |
| `list_comments` | 코멘트 조회 | "PROJ-789 코멘트들 알려줘" |
| `search_work_items` | 항목 검색 | "로그인 관련 이슈 검색해줘" |
| `generate_daily_report` | 일일 리포트 | "Daily Report 작성해줘" |
| `generate_weekly_report` | 주간 리포트 | "Weekly Report 작성해줘" |

### 자연어 예시

```bash
# 조회
plane ask "나에게 할당된 모든 work-items 보여줘"
plane ask "Todo 상태인 아이템들 조회"
plane ask "우선순위 높은 버그들 찾아줘"
plane ask "이번 주에 만든 작업들"

# 상태 변경
plane ask "PROJ-123을 In Progress로 옮겨줘"
plane ask "그 카드 Done으로 변경해줘"
plane ask "Todo -> In Progress"

# 생성
plane ask "신규 VOC '로그인 오류' 추가해줘"
plane ask "버그 'API 오류' 만들어줘"
plane ask "우선순위 높은 태스크 '리팩토링' 추가"

# 삭제
plane ask "PROJ-456 삭제해줘"
plane ask "그거 삭제"

# 코멘트
plane ask "PROJ-789 코멘트들 알려줘"
plane ask "방금 본 카드의 코멘트 보여줘"

# 리포트
plane ask "Daily Report 작성해줘"
plane ask "오늘 한 일 정리해줘"
plane ask "Weekly Report 작성해줘"
plane ask "이번 주 리포트 생성"
```

### 참조 해석

세션 컨텍스트를 유지하여 참조를 해석합니다:

```bash
plane chat
> 나에게 할당된 work-items 보여줘
  # 목록 표시 (last_list에 저장)

> 첫 번째 카드 상세 보여줘
  # last_list[0] 참조

> 그거 In Progress로 옮겨줘
  # last_focus 참조

> 코멘트 알려줘
  # last_focus 참조

> 그거 삭제해줘
  # last_focus 참조, 확인 요청
```

### 엣지 케이스 처리

| 입력 | 처리 |
|------|------|
| 빈 입력 | clarification 요청 |
| 모호한 입력 ("버그") | 생성 vs 검색 질문 |
| 불완전한 입력 ("옮겨줘") | 대상 ID 요청 |
| 오타 ("워크아이템") | fuzzy 매칭으로 처리 |
| 참조 없이 ("그거") | 컨텍스트 확인 후 clarification |

---

## 결정적 명령어

자연어 대신 명시적인 명령어 사용 가능:

### 인증

```bash
plane auth login --host HOST --api-key KEY --workspace WORKSPACE
plane auth status
plane auth logout
```

### 이슈 관리

```bash
# 목록 조회
plane issue list --assignee me --state Todo --priority high

# 상세 조회
plane issue view PROJ-123

# 생성
plane issue create --title "로그인 오류" --type bug --priority high

# 상태 변경
plane issue move PROJ-123 --to "In Progress"

# 삭제
plane issue delete PROJ-456 --force

# 코멘트
plane issue comments PROJ-789
```

### 리포트

```bash
# 일일 리포트
plane report daily --assignee me --date 2024-01-15

# 주간 리포트
plane report weekly --assignee me --start 2024-01-08
```

### 설정

```bash
# 현재 설정 확인
plane config show

# 설정 변경
plane config set workspace my-workspace
plane config set project my-project

# 프로필 관리
plane config profile list
plane config profile switch work
```

---

## 설정

### 설정 파일 위치

| 파일 | 위치 |
|------|------|
| 전역 설정 | `~/.config/plane-cli/config.yaml` |
| 로컬 설정 | `.plane-cli/config.yaml` (현재 디렉터리) |

### 설정 예시

```yaml
default_profile: work
profiles:
  work:
    host: https://plane.company.com
    workspace: engineering
    project: backend
    output_format: table
    language: ko
    llm_base_url: https://llm.company.com/v1
    llm_model: gpt-4o
  personal:
    host: https://api.plane.so
    workspace: my-workspace
    output_format: json
```

### 환경변수

```bash
# Plane API
export PLANE_HOST=https://plane.company.com
export PLANE_API_KEY=plane_api_xxx
export PLANE_WORKSPACE=engineering
export PLANE_PROJECT=backend

# LLM (OpenAI-Compatible)
export LLM_BASE_URL=https://llm.company.com/v1
export LLM_API_KEY=sk-xxx
export LLM_MODEL=gpt-4o

# CLI 설정
export PLANE_OUTPUT_FORMAT=table
export PLANE_LANGUAGE=ko
```

---

## 배포

### Windows exe 빌드

```bash
pip install pyinstaller
pyinstaller plane-cli.spec
# dist/plane.exe 생성
```

### Docker 배포

```bash
# 이미지 빌드
docker build -t plane-cli:latest .

# 실행
docker run -it plane-cli --help

# docker-compose 사용
docker-compose up -d
```

### Synology NAS

```bash
# 1. 이미지 빌드
docker build -t plane-cli:latest .

# 2. 컨테이너 실행
docker run -d \
  --name plane-cli \
  -e PLANE_HOST=https://plane.company.com \
  -e PLANE_API_KEY=xxx \
  -e LLM_BASE_URL=https://llm.company.com/v1 \
  -v plane-config:/home/plane/.config/plane-cli \
  -v plane-data:/home/plane/.local/share/plane-cli \
  plane-cli:latest
```

---

## 아키텍처

```
┌─────────────────────────────────────────────────────────────┐
│                         CLI Layer                            │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐            │
│  │   ask   │ │  chat   │ │  issue  │ │ report  │            │
│  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘            │
└───────┼──────────┼──────────┼──────────┼─────────────────────┘
        │          │          │          │
┌───────┴──────────┴──────────┴──────────┴─────────────────────┐
│                      Application Layer                       │
│  ┌─────────────────┐  ┌─────────────────┐                   │
│  │ IntentDispatcher│  │  EntityResolver │                   │
│  └────────┬────────┘  └────────┬────────┘                   │
│           │                    │                             │
│  ┌────────┴────────────────────┴────────┐                   │
│  │           App Services                │                   │
│  │  WorkItems │ Comments │ Reports      │                   │
│  └──────────────────────┬───────────────┘                   │
└─────────────────────────┼───────────────────────────────────┘
                          │
┌─────────────────────────┴───────────────────────────────────┐
│                       NLU Engine                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │
│  │  Intent     │  │  Entity     │  │ Clarifier   │          │
│  │ Classifier  │  │ Extractor   │  │             │          │
│  └─────────────┘  └─────────────┘  └─────────────┘          │
└─────────────────────────────────────────────────────────────┘
                          │
┌─────────────────────────┴───────────────────────────────────┐
│                      Plane Gateway                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐          │
│  │ SDK Gateway │  │ REST Gateway│  │ Rate Limiter│          │
│  │  (primary)  │  │  (fallback) │  │  60 req/min │          │
│  └─────────────┘  └─────────────┘  └─────────────┘          │
└─────────────────────────────────────────────────────────────┘
                          │
                    Plane API
```

### 디렉터리 구조

```
src/plane_cli/
├── main.py              # CLI 진입점
├── cli/                 # CLI 명령어
│   ├── ask.py           # 자연어 one-shot
│   ├── chat.py          # 대화형 모드
│   ├── issue.py         # 이슈 관리
│   ├── report.py        # 리포트 생성
│   └── auth.py          # 인증 관리
├── nlu/                 # 자연어 이해
│   ├── engine.py        # NLU 엔진
│   ├── schemas.py       # Intent/Entity 스키마
│   ├── prompts.py       # 한국어 프롬프트
│   └── intents.py       # Intent 레지스트리
├── plane/               # Plane API
│   ├── gateway.py       # 게이트웨이 인터페이스
│   ├── sdk_gateway.py   # SDK 어댑터
│   └── rest_gateway.py  # REST 어댑터
├── app/                 # 애플리케이션 서비스
│   ├── dispatcher.py    # Intent 디스패처
│   ├── resolvers.py     # 엔티티 해석
│   └── services/        # 비즈니스 로직
├── session/             # 세션 관리
│   ├── store.py         # SQLite 저장소
│   └── context.py       # 컨텍스트 관리
├── output/              # 출력 렌더링
│   └── renderers.py     # table/json/yaml
└── core/                # 핵심 모듈
    ├── config.py        # 설정 관리
    ├── auth.py          # 인증
    └── errors.py        # 에러 정의
```

---

## 개발

### 개발 환경 설정

```bash
# 저장소 클론
git clone https://github.com/your-org/plane-cli.git
cd plane-cli

# 가상환경 생성
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 개발 의존성 설치
pip install -e ".[dev]"
```

### 테스트 실행

```bash
# 전체 테스트
pytest

# NLU 테스트만
pytest tests/unit/test_nlu.py -v

# 포괄적 테스트
pytest tests/e2e/test_nlu_comprehensive.py -v

# 커버리지 포함
pytest --cov=src/plane_cli tests/
```

### 코드 품질

```bash
# 린트
ruff check src/

# 타입 검사
mypy src/

# 포맷팅
ruff format src/
```

---

## 라이선스

MIT License