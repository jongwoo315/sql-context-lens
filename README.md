# SQL Context Lens

넓은 프로덕션 스키마를 위한 스키마 인식형 Text-to-SQL 디버거.

SQL Context Lens는 **컨텍스트 구성 과정**을 눈에 보이게 만듭니다:
• 자연어 분석 질문에 가장 잘 맞는 테이블과 컬럼을 랭킹합니다
• SQL 생성을 뒷받침하는 데 사용된 조인 경로를 보여줍니다
• 테넌트/시간 가드레일을 적용해 SQL을 생성합니다
• 누락된 필터, 알 수 없는 식별자, 잘못된 조인 같은 실패 버킷으로 SQL을 디버깅합니다
• 검색 및 그라운딩 품질을 측정할 수 있도록 평가 엔드포인트를 함께 제공합니다

## 데이터 서비스 AI 역할에서 이 프로젝트가 중요한 이유

이 프로젝트는 **실용적인 지식 시스템과 데이터 서비스 AI**를 위한 포트폴리오 산출물입니다:
• **검색 품질**: 스키마 랭킹이 질문과 가장 관련성 높은 테이블/컬럼을 드러냅니다
• **그라운딩**: 생성된 SQL이 사용한 스키마 근거를 인용합니다
• **백엔드 오케스트레이션**: FastAPI가 랭킹, 조인 계획, SQL 생성, SQL 린트/디버그 흐름을 조율합니다
• **평가/관측성**: 내장 평가 스위트가 검색 실패와 SQL 디버그 버킷을 리포트합니다

## Stack

• `backend/` — FastAPI + uv로 관리되는 Python 패키지
• `frontend/` — Vite 기반 React SPA

## Workflow

1. “monthly paid revenue by region” 같은 분석 질문을 입력합니다.
2. 백엔드가 스키마 컨텍스트를 랭킹하고 조인 경로를 제안합니다.
3. SQL Context Lens가 가드레일이 적용된 그라운딩된 SQL을 생성합니다.
4. SQL을 편집하고 디버거를 실행해 컨텍스트 구성 실패를 짚어낼 수 있습니다.
5. 평가 패널이 대표 질문들에 대해 시스템이 어떻게 동작하는지 보여줍니다.

## Local run

### Backend

```bash
cd backend
uv sync
uv run uvicorn src.sql_context_lens_backend.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

프론트엔드는 FastAPI API가 `http://localhost:8000`에 있다고 가정합니다.

## API highlights

• `POST /api/analyze` — 스키마 컨텍스트 랭킹 + SQL 생성
• `POST /api/debug-sql` — SQL 실패를 버킷으로 분류
• `GET /api/evals` — 번들된 평가 케이스 실행
• `GET /api/schema` — 데모 스키마 그래프 확인
