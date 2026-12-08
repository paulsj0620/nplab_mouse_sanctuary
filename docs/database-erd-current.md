# Mouse Sanctuary — 실제 ERD

검증일: 2026-11-26. 현재 로컬 프로젝트 `nplab_mouse_sanctuary`의 `data/lab.sqlite`를 읽기 전용으로 조사하고, `scripts/app/server.py`, `static/chart.js`, FCS/Gating 코드를 대조했다. 운영 서버를 실시간 조사한 결과는 아니다. 실제 데이터·계정·코드는 변경하지 않았다.

## 1. 손그림과 실제 구현의 대응

손그림은 **측정 항목을 찾아가는 메뉴의 분류 구조**다. 실제 저장 구조는 마우스(`mice`)와 측정 정의(`metrics`) 사이를 관측값(`measurements`)이 연결한다. Category, Organ, Panel, Pathway, Gene는 현재 독립 SQL 테이블이 아니다.

| 분류 | 현재 선택 경로 | 실제 저장 위치 |
|---|---|---|
| Metabolic outcome | Weight-timeline / Weight-endpoint / ITT / OGTT → 항목 | metrics.name/unit, measurements.timepoint/value |
| Histology | Organ → HE·H&E·PSR·lipid droplet 등의 항목 | metrics.organ/name/unit |
| Flow cytometry | Organ → Panel → Gate → Frequency·MFI·Absolute Count 등 | metrics.organ/gate/parent_gate/denominator/name, identity JSON의 panel |
| qPCR | Organ → Pathway → 항목(유전자) | metrics.organ/name, identity JSON의 pathway |

메뉴는 수치가 있는 항목을 근거로 만들어진다. qPCR 유전자·pathway 예시는 지원하는 분류 방식이지, 해당 유전자 데이터가 현재 업로드됐다는 뜻은 아니다. Panel이 명시되지 않으면 원본 파일명에서 추론하거나 미지정으로 표시한다. 체중의 timeline/endpoint는 별도 테이블이 아니라 같은 측정 정의의 시간 표현이다.

```mermaid
flowchart LR
  A[Metabolic outcome] --> A1[검사 / 체중 timeline·endpoint]
  B[Histology] --> B1[장기 → 측정 항목]
  C[Flow cytometry] --> C1[장기 → 패널 → gate → 지표]
  D[qPCR] --> D1[장기 → pathway → 유전자 항목]
  A1 -. UI 분류 .-> M[(metrics)]
  B1 -. UI 분류 .-> M
  C1 -. UI 분류 .-> M
  D1 -. UI 분류 .-> M
  M --> V[(measurements)]
  U[(mice)] --> V
  S[(uploads)] --> V
```

## 2. 실제 SQL ERD — 전체 18개 테이블

아래 연결선은 `PRAGMA foreign_key_list`에서 확인한 실제 외래키다. `||`는 필수 한 부모, `o|`는 선택적 한 부모, `o{`는 0개 이상 자식이다. 선택성은 현재 SQLite 선언 기준이며 애플리케이션이 추가로 요구하는 입력 규칙과 다를 수 있다.

```mermaid
erDiagram
    users o|--o{ events : "actor"
    users ||--o{ experiment_files : "created_by"
    fcs_files ||--o{ experiment_files : "file_id"
    fcs_files ||--o| fcs_external : "file_id"
    users ||--o{ fcs_files : "owner"
    mice o|--o{ fcs_runs : "mouse_id"
    fcs_files o|--o{ fcs_runs : "wsp_id"
    fcs_files ||--o{ fcs_runs : "fcs_id"
    users ||--o{ fcs_runs : "owner"
    users ||--o{ fcs_transfers : "owner"
    users o|--o{ login_history : "user_id"
    uploads o|--o{ measurements : "upload_id"
    metrics ||--o{ measurements : "metric_id"
    mice ||--o{ measurements : "mouse_id"
    users o|--o{ sessions : "user_id"
    strategy_sources ||--o{ strategy_images : "source_id"
    mice ||--o{ upload_mice : "mouse_id"
    uploads ||--o{ upload_mice : "upload_id"
    users o|--o{ uploads : "owner"
    events {
        INTEGER id PK
        INTEGER actor FK
        TEXT action
        TEXT entity
        TEXT entity_id
        TEXT before_json
        TEXT after_json
        TEXT reason
        TEXT created_at
    }
    experiment_files {
        INTEGER id PK
        TEXT file_id FK
        TEXT experiment
        TEXT mouse_id
        INTEGER created_by FK
        TEXT created_at
    }
    fcs_external {
        TEXT file_id PK, FK
        TEXT source_uri
    }
    fcs_files {
        TEXT id PK
        INTEGER owner FK
        TEXT filename
        TEXT kind
        INTEGER size
        TEXT sha256
        TEXT created_at
        TEXT note
    }
    fcs_runs {
        TEXT id PK
        INTEGER owner FK
        TEXT fcs_id FK
        TEXT wsp_id FK
        TEXT mouse_id FK
        TEXT organ
        TEXT status
        TEXT created_at
        TEXT finished_at
        TEXT error
        TEXT result
        TEXT edit_spec
    }
    fcs_transfers {
        TEXT id PK
        INTEGER owner FK
        TEXT filename
        INTEGER size
        INTEGER received
        TEXT created_at
        TEXT file_id
    }
    login_history {
        INTEGER id PK
        INTEGER user_id FK
        TEXT username
        TEXT outcome
        TEXT created_at
    }
    measurements {
        INTEGER id PK
        TEXT mouse_id FK
        INTEGER metric_id FK
        TEXT timepoint
        TEXT replicate
        REAL value
        TEXT missing_reason
        INTEGER version
        TEXT upload_id FK
        INTEGER source_row
    }
    metrics {
        INTEGER id PK
        TEXT identity UK
        TEXT name
        TEXT unit
        TEXT organ
        TEXT gate
        TEXT parent_gate
        TEXT denominator
    }
    mice {
        TEXT mouse_id PK
        TEXT group_name
        TEXT experiment
        TEXT weeks
        TEXT diet
        TEXT note
        INTEGER excluded
        INTEGER version
        TEXT source
    }
    presets {
        INTEGER id PK
        TEXT name UK
        TEXT config
        INTEGER version
        TEXT updated_at
    }
    qa_retired_data {
        INTEGER id PK
        TEXT created_at
        TEXT payload
    }
    sessions {
        TEXT token PK
        INTEGER user_id FK
        TEXT csrf
        REAL expires
    }
    strategy_images {
        TEXT id PK
        TEXT source_id FK
        TEXT member
        TEXT sheet
        TEXT anchor
        BLOB original
        TEXT mime
        TEXT extension
        TEXT experiment
        TEXT organ
        TEXT panel
        TEXT description
        TEXT status
        INTEGER version
    }
    strategy_sources {
        TEXT id PK
        TEXT filename
        BLOB original
        TEXT created_at
    }
    upload_mice {
        TEXT upload_id PK, FK
        TEXT mouse_id PK, FK
    }
    uploads {
        TEXT id PK
        TEXT filename
        TEXT sha256
        BLOB original
        INTEGER owner FK
        TEXT created_at
        TEXT status
        TEXT mapping
    }
    users {
        INTEGER id PK
        TEXT username UK
        TEXT password
        TEXT salt
        TEXT role
        TEXT created_at
    }
```

## 3. 핵심 제약과 저장 의미

- `measurements`: UNIQUE(mouse_id, metric_id, timepoint, replicate). 관측 단위는 **마우스 × 측정 정의 × 시점 × 반복**. `value=NULL`은 결측이며 0과 다르다.
- `mice`: experiment, weeks, diet, group_name은 컬럼이다. 실험/식이 테이블에 대한 FK는 없다. excluded는 원본 삭제 없이 분석 제외를 나타낸다.
- `metrics.identity`: UNIQUE인 JSON 문자열. 패널/pathway 등 추가 분류도 포함할 수 있다. organ/gate도 독립 개체가 아니라 컬럼이다.
- `uploads` → `upload_mice` ← `mice`: 원본 업로드와 등록 마우스의 다대다 관계. upload_mice는 복합 PK(upload_id, mouse_id).
- `measurements.upload_id`는 nullable. 원본이 연결된 관측값은 source_row로 출처를 추적한다.
- `experiment_files`: UNIQUE(file_id, experiment, mouse_id). file_id와 created_by만 FK이며, experiment와 mouse_id는 일반 문자열이다. mice로 연결된 FK 선을 그리면 실제 구조와 다르다.
- `fcs_runs`: fcs_id는 필수, wsp_id와 mouse_id는 선택적 FK. result/edit_spec은 JSON 내용이며 별도 관계형 gate 테이블이 아니다.
- `fcs_transfers.file_id`는 논리적 파일 참조이고 FK가 아니다. `events.entity/entity_id` 역시 다형적 논리 참조이며 각 테이블에 대한 FK가 없다.
- `strategy_images`는 strategy_sources에만 FK가 있다. experiment/organ/panel은 문자열이며 metrics/fcs_runs와 직접 SQL JOIN 관계가 정의되어 있지 않다.
- `presets.config`는 공유 그래프 설정 JSON이다. 내부 metric ID는 SQL FK가 아니다. `qa_retired_data`는 퇴역 QA 데이터 보관 테이블이다.
- users.password/salt는 인증용 해시·솔트이며 평문 비밀번호가 아니다. 이 문서에는 실제 계정값이나 인증값을 포함하지 않았다.

## 4. 관계형 DB 밖의 저장소

```mermaid
flowchart LR
  F[(lab.sqlite / fcs_files)] -. sha256·파일 식별자 .-> O[외부 FCS/WSP 원본·미러]
  R[(lab.sqlite / fcs_runs)] -. result 내 산출물 참조 .-> X[분석 배열·그림·결과 파일]
  P[(lab.sqlite / users)] -. user_id 논리 연결 / SQL FK 없음 .-> L[(portal-preferences.sqlite / preferences)]
  J[infection.json] --> H[studies: H2·H3]
  H --> I[records: 생존·체중 이력]
  J --> N[infection_roster: 주령·dpi·식이]
  J --> K[id_mapping: HH1 ↔ Perakakis ID]
  J -. SHA256 .-> W[원본 XLSX]
```

- Infection은 `data/survival/infection.json`에 저장된다. records에는 mouse_id(HH1), perakakis_id(있는 경우), group, time, event, baseline_weight, last_weight/last_day, weights 배열 등이 있다. roster와 mapping의 관계는 애플리케이션 수준이며 SQL FK가 아니다. 본체 mice 테이블과 통합 JOIN된 구조로 그리지 않았다.
- 감염 후 경과일은 dpi. 주령 weeks와 구별한다. Perakakis ID가 있으면 우선 표시하고, 없으면 HH 번호를 표시한다.
- Portal의 preferences(user_id INTEGER PRIMARY KEY, language TEXT NOT NULL)는 별도 SQLite 파일에 생성된다. server.py의 생성 구문으로 확인했으며 현재 로컬 data 폴더에는 이 별도 DB가 없었다.
- Graph 초안·Infection 선택 상태는 계정별 브라우저 localStorage에 보관되며, 공유 presets 테이블과 구별한다.

## 5. 검증 근거

- data/lab.sqlite: sqlite_master, table_info, foreign_key_list, index_list/index_info — 18 tables.
- static/chart.js: 실제 측정 메뉴 분류 및 identity.panel/pathway 처리.
- scripts/app/service.py, scripts/fcs/fcs_storage.py, scripts/app/strategies.py: 테이블 생성과 저장 책임.
- scripts/app/server.py: Infection 파일 읽기, Portal preferences 별도 저장.
- 기존 docs/database-erd.md는 이전 8/11테이블 설명을 포함하므로 현재 스냅샷에는 누락된 확장 테이블이 있다. 이 문서는 현재 DB에서 다시 추출했다.
