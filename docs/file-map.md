# 파일 위치와 역할 — 2026-11-30

프로젝트 루트: `/Users/paul/WorkInProgress/nplab_mouse_sanctuary`. 경로는 이 루트 기준이다. 파일 역할은 현재 소스·함수·문서에서 확인했다. 운영 상태를 오늘 재확인한 문서는 아니다.

## 수정 작업별 진입점

| 작업 | 우선 확인 |
|---|---|
| 일반 Graph·축·선택 복원 | static/app.js → chart.js → index.html/style.css |
| Infection·ID·생존 검정 | static/survival.js → server.py public_survival → data/survival/infection.json |
| 가져오기·DB 쓰기 | validation.py → service.py; 정리본은 import_consolidated.py |
| Gating 이미지 | strategies.js → scripts/app/strategies.py |
| FCS gate·WSP | fcs.js → fcs_storage.py → worker/edit/export |
| Portal·인증·권한 | static/portal/* → server.py → service.py/security.py |
| 배포·백업 | docs/github-deployment.md, backup-and-restore.md → deployment/maintenance |

## 코드·설정·문서 파일별 목록

### `.github/workflows/alwaysdata.yml`
GitHub 테스트 및 조건부 운영 배포 자동화.

### `.gitignore`
DB·연구 원본·outputs·개인 설정·환경·비밀키·백업 제외 규칙.

### `AGENTS.md`
작업 규약, 최신 확정 상태, 데이터 해석 및 날짜별 변경 이력. 현재 요약을 먼저 읽는다.

### `README.md`
설치·실행·주요 기능과 문서 진입점.

### `config/backup.json`
장치 전용 백업 목적지·설정. Git 제외.

### `config/experiment_types.json`
기본식이/식이중재 등 실험 분류 설정.

### `config/fcs_access.example.json`
FCS 접근 설정 예시. 실제 설정이 아님.

### `config/fcs_access.json`
장치 전용 FCS 접근 허용 설정. 내용은 문서에 복사하지 않음.

### `config/fcs_paths.example.json`
WSP/SMB 원본 경로 매핑 예시.

### `config/fcs_paths.json`
장치 전용 원본 경로 매핑. 내용은 문서에 복사하지 않음.

### `config/import_profiles.json`
가져오기 프로필 및 명시적으로 확인된 변환 설정.

### `data/lab.sqlite`
개발 DB: 계정·마우스·측정·원본·감사·FCS/Gating 카탈로그. 운영 DB와 별개.

### `data/survival/infection.json`
현재 H2/H3 생존 데이터·체중 이력·Perakakis 연결·원본 출처·사용자 정정 기록.

### `deploy/enable-private-access.command`
서비스 설치/중단/사설 접근 관련 실행 도구 또는 운영 안내. 실행 전 내용을 확인.

### `deploy/install-services.command`
서비스 설치/중단/사설 접근 관련 실행 도구 또는 운영 안내. 실행 전 내용을 확인.

### `deploy/stop-services.command`
서비스 설치/중단/사설 접근 관련 실행 도구 또는 운영 안내. 실행 전 내용을 확인.

### `docs/backup-and-restore.md`
문서: Automatic SMB backup

### `docs/database-erd-current.md`
2026-11-26 실제 로컬 18테이블/19외래키와 SQL 밖 저장소를 조사한 상세 ERD.

### `docs/database-erd.md`
이전 ERD 및 메뉴 개념 설명. 과거 8/11테이블 숫자는 현재 전체 스키마가 아님.

### `docs/fcs-explorer.md`
문서: FACS — initial implementation

### `docs/github-deployment.md`
문서: Two-device development and alwaysdata deployment

### `docs/windows-transfer.md`
문서: Run the current data on Windows

### `requirements/requirements-fcs.txt`
Python 의존성 목록. FCS 전용 환경과 주 앱 환경을 구별.

### `requirements/requirements.txt`
Python 의존성 목록. FCS 전용 환경과 주 앱 환경을 구별.

### `scripts/README.md`
프로젝트 보조 파일. 파일명 및 상위 폴더 기준으로 사용 전 확인.

### `scripts/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/app/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/app/experiments.py`
실험별 명단·원본 스프레드시트·FCS 연결 조회/연결.

주요 진입점: `workspace`, `link_file`.

### `scripts/app/security.py`
로그인 시도 제한과 신뢰할 수 있는 클라이언트 IP 처리.

주요 진입점: `LoginLimiter`, `client_ip`.

### `scripts/app/server.py`
HTTP 라우팅·정적 파일·로그인 권한·Portal 진입·서바이벌 응답·외부 공개 경계.

주요 진입점: `portal_language`, `build_version`, `public_survival`, `fcs_allowed`, `public_user`, `visible_audit`, `Handler`, `BoundedHTTPServer`, `IPv6Server`, `make_server`.

### `scripts/app/service.py`
SQLite 스키마와 Store. 계정·세션·업로드·관측값·원본 보존·수정 감사·프리셋 트랜잭션.

주요 진입점: `stamp`, `dump`, `Problem`, `required`, `clean`, `metric_identity`, `number`, `ClosingConnection`, `Store`.

### `scripts/app/strategies.py`
XLSX 이미지 추출 및 원본 보존, Gating 카탈로그와 버전 검토.

주요 진입점: `extract`, `StrategyLibrary`.

### `scripts/deployment/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/deployment/alwaysdata.py`
코드 허용 목록·릴리스 패키징·배포·전환. 연구 데이터 전송과 분리.

주요 진입점: `release_id`, `archive`, `switch`, `receive`, `main`.

### `scripts/deployment/macmini.py`
Prepare reviewable macOS user services. Does not install or enable remote access.

주요 진입점: `prepare`, `backup`, `main`.

### `scripts/deployment/setup_lan.py`
Install private-subnet-only user services; never opens router/firewall rules.

### `scripts/deployment/workday_awake.py`
Prevent idle sleep on weekdays 09:00–17:00 in the Mac's local timezone.

주요 진입점: `remaining_seconds`, `agent_config`, `main`.

### `scripts/fcs/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/fcs/fcs_combine.py`
Combine immutable analysis coordinates; originals are never rewritten.

주요 진입점: `signature`, `combine`.

### `scripts/fcs/fcs_combined_export.py`
Multi-sample WSP carrying the combined common gates, with event-mask validation.

주요 진입점: `export_combined`.

### `scripts/fcs/fcs_copy.py`
Bounded subprocess for reading an approved SMB source; never writes to that share.

주요 진입점: `copy_source`.

### `scripts/fcs/fcs_edit.py`
Versioned gate edits in the immutable analysis's exact transformed coordinates.

주요 진입점: `validate_edit`, `apply_edits`.

### `scripts/fcs/fcs_export.py`
FlowJo v10 WSP copy with selected-sample gate changes, preserving other XML.

주요 진입점: `q`, `population_map`, `export_workspace`.

### `scripts/fcs/fcs_probe.py`
Read-only, bounded by caller: validate and hash an approved shared FCS.

주요 진입점: `probe`.

### `scripts/fcs/fcs_references.py`
Read WSP references and map only administrator-configured SMB roots.

주요 진입점: `mappings`, `windows_path`, `mapped_path`, `references`.

### `scripts/fcs/fcs_storage.py`
Append-only original-file catalogue, resumable binary upload and serial analysis queue.

주요 진입점: `digest`, `durable_dir`, `immutable_copy`, `FCSLibrary`.

### `scripts/fcs/fcs_worker.py`
Isolated FlowKit worker. Original FCS/WSP files are read-only inputs.

주요 진입점: `workspace_metadata`, `analyze`.

### `scripts/imports/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/imports/facs.py`
FlowJo XLS 요약값·샘플명·계산 count 및 출처 읽기.

주요 진입점: `is_header`, `describe`, `confirmed_count_profile`, `read_xls`.

### `scripts/imports/histology.py`
좌우 병렬 histology 표 정규화, 행·셀 출처 보존.

주요 진입점: `normalize`.

### `scripts/imports/import_consolidated.py`
정리 workbook을 DB에 감사 이력과 함께 반영. 기본 dry-run, --apply는 실제 변경.

주요 진입점: `run`.

### `scripts/imports/polish_masld.py`
11개 MASLD 원본의 읽기 전용 추출·ID aliases·측정 정리·충돌 및 provenance 생성.

주요 진입점: `text`, `diet`, `digest`, `run`.

### `scripts/imports/validation.py`
가져오기 전 ID·중복·단위·충돌 검토. 관측값을 쓰지 않는 사전 검증.

주요 진입점: `review`.

### `scripts/maintenance/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/maintenance/backup.py`
Consistent SQLite backup. Never copy a live database file by hand.

### `scripts/maintenance/fcs_backup.py`
Back up and restore the FCS assets referenced by a consistent SQLite snapshot.

주요 진입점: `backup_assets`, `restore_bundle`.

### `scripts/maintenance/smb_backup.py`
Verified snapshot backup, resumable SMB publication, and non-overwriting restore.

주요 진입점: `write_json`, `safe_path`, `snapshot`, `copy_verified`, `transfer`, `restore`, `network_worker`, `scheduled`, `main`.

### `scripts/paths.py`
프로젝트 ROOT 계산. 폴더 이름 변경 시 하드코딩 경로와 구별.

### `scripts/statistics/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/statistics/statistical.py`
독립 집단 one-way ANOVA 및 Tukey HSD/Kramer. 생존 검정은 survival.js에 별도 구현.

주요 진입점: `analyze_panel`, `analyze_board`.

### `scripts/tests/__init__.py`
Python 패키지 선언. 독립 실행 진입점이 아니다.

### `scripts/tests/js/survival.test.cjs`
JavaScript 회귀 검증: survival.test

### `scripts/tests/js/test_chart.cjs`
JavaScript 회귀 검증: test_chart

### `scripts/tests/js/test_fcs_bulk.cjs`
JavaScript 회귀 검증: test_fcs_bulk

### `scripts/tests/js/test_fcs_plot_request.cjs`
JavaScript 회귀 검증: test_fcs_plot_request

### `scripts/tests/js/test_i18n.cjs`
JavaScript 회귀 검증: test_i18n

### `scripts/tests/run.py`
Run both test environments from the project root.

### `scripts/tests/test_account_http.py`
회귀 테스트: test_http_csrf_self_scope_and_password_revocation, test_password_attempt_limit

주요 진입점: `AccountHTTPTests`.

### `scripts/tests/test_accounts.py`
회귀 테스트: test_admin_and_self_rename_preserve_id_session_and_history, test_authorization_duplicate_conflict_and_blank, test_password_change_revokes_only_owner_sessions_and_does_not_log_secrets, test_rejected_password_changes_preserve_sessions_and_password

주요 진입점: `AccountTests`.

### `scripts/tests/test_connection_lifecycle.py`
회귀 테스트: test_context_closes_even_when_references_remain, test_commit_and_rollback_before_close

주요 진입점: `ConnectionLifecycleTests`.

### `scripts/tests/test_experiments.py`
회귀 테스트: test_metadata_only_and_later_measurements, test_metadata_duplicate_and_conflict, test_file_link_and_unlink_preserve_original

주요 진입점: `ExperimentTests`.

### `scripts/tests/test_facs.py`
회귀 테스트: test_samples_control_summary_and_acquisition_suffix, test_zero_missing_controls_and_provenance, test_review_and_control_inclusion_guard, test_calculated_block_requires_definition, test_duplicate_mouse_mapping_rolls_back, test_mfi_snapshot_uses_exact_original_column_without_changing_metric_identity

주요 진입점: `FacsTests`.

### `scripts/tests/test_fcs_access.py`
회귀 테스트: test_access

주요 진입점: `AccessTests`.

### `scripts/tests/test_fcs_combine.py`
회귀 테스트: test_pool_common_gates_edit_and_source_counts

주요 진입점: `CombineTests`.

### `scripts/tests/test_fcs_export.py`
회귀 테스트: test_rename_move_and_new_child_preserve_transform, test_wrong_hash_and_axis_layout_fail_closed, test_unedited_geometry_kept_verbatim, test_delete_original_then_add_new, test_delete_all

주요 진입점: `ExportTests`.

### `scripts/tests/test_fcs_http.py`
회귀 테스트: test_binary_upload_csrf_owner_download_and_immutable_bytes

주요 진입점: `FCSHTTPTests`.

### `scripts/tests/test_fcs_library.py`
회귀 테스트: test_large_resumable_upload_integrity_and_idempotence, test_crash_tail_recovery_and_immutable_catalogue, test_invalid_type_and_xml_entities_rejected, test_full_backup_restore_keeps_originals_and_pending_uploads, test_analysis_metadata_does_not_modify_existing_measurements, test_gate_edit_is_append_only_and_records_lineage

주요 진입점: `LibraryTests`.

### `scripts/tests/test_fcs_link.py`
회귀 테스트: test_link_no_copy_change_detection_and_backup

주요 진입점: `LinkTests`.

### `scripts/tests/test_fcs_references.py`
회귀 테스트: test_path_mapping_and_denial, test_list_missing_files_and_original_uri, test_import_copies_without_touching_source_and_audits

주요 진입점: `ReferenceTests`.

### `scripts/tests/test_gate_edit.py`
회귀 테스트: test_parent_changes_propagate_and_originals_survive, test_invalid_shapes, test_delete_subtree_remaps_and_allows_later_edit

주요 진입점: `GateTests`.

### `scripts/tests/test_import_review.py`
회귀 테스트: test_unknown_ids_explicit_registration_and_read_only_preview, test_duplicate_file_database_and_roster_mismatch, test_token_binds_mapping_and_database_revision, test_owner_and_invalid_values

주요 진입점: `ImportReviewTests`.

### `scripts/tests/test_login_history.py`
회귀 테스트: test_success_failure_and_immutable_secret_free_records, test_pagination_and_snapshot_username, test_http_admin_only_and_rate_limited_attempts

주요 진입점: `LoginHistoryTests`.

### `scripts/tests/test_security_hardening.py`
회귀 테스트: test_success_does_not_exhaust_limit_and_failures_expire, test_ip_inflight_and_memory_bounds, test_only_hosted_trusts_replaced_proxy_header, test_access_revocation_authorization_and_preservation, test_hosted_start_does_not_migrate_or_change_existing_data, test_duplicate_pending_upload_reuses_original_at_limit, test_total_user_pending_and_disk_limits_preserve_files, test_concurrent_quota_enforcement, test_csv_limits_and_oversized_encoded_input, test_http_access_csrf_and_hsts

주요 진입점: `LimiterTests`, `StoreSecurityTests`.

### `scripts/tests/test_service.py`
회귀 테스트: test_new_mice_dynamic_metrics_missing_zero_and_reopen, test_import_same_gene_in_separate_pathways, test_duplicate_rolls_back_new_mouse_metric_and_audit, test_two_editors_conflict_never_overwrites, test_simultaneous_uploads_and_owner_isolation, test_global_exclusion_restore_and_immutable_sources, test_login_role_and_preset_conflict, test_xlsx_and_source_row_preserved, test_invalid_nonfinite_or_percent_does_not_commit, test_sample_selection_saves_global_exclusions_and_audit, test_sample_selection_conflict_rolls_back_entire_batch, test_dashboard_preset_keeps_independent_panels_and_validates_limits

주요 진입점: `encoded`, `mapping`, `StoreTests`.

### `scripts/tests/test_smb_backup.py`
회귀 테스트: test_roundtrip_and_corrupt_existing_destination, test_traversal_rejected

주요 진입점: `BackupTests`.

### `scripts/tests/test_statistical.py`
회귀 테스트: test_experiment_scope_keeps_di_controls_and_empty_scope, test_mouse_scope_matches_selected_controls_and_exclusions, test_analytical_anova_and_all_pairs_family, test_tukey_matches_published_scipy_example, test_selection_missing_zero_and_hidden_groups_change_the_analysis, test_insufficient_constant_and_repeated_data_are_not_reported_as_pvalues, test_revision_and_filters

주요 진입점: `snapshot`, `StatisticalTests`.

### `scripts/tests/test_strategies.py`
회귀 테스트: test_preservation_idempotence_visibility_and_review, test_invalid_and_admin_only

주요 진입점: `workbook`, `StrategyTests`.

### `start-windows.cmd`
플랫폼별 앱 실행 진입점. 운영 서비스와 중복 실행하지 않음.

### `start.command`
플랫폼별 앱 실행 진입점. 운영 서비스와 중복 실행하지 않음.

### `static/app.js`
주 앱 상태·탭·Import/Data/Graph·계정 UI. Graph 초안 저장, Infection 복원 시작 이벤트, Y축 입력 검증 포함.

### `static/chart.js`
측정 선택 분류, 데이터 그룹화·요약, SVG 그래프·축·오차막대·주석·합성 내보내기.

### `static/fcs.js`
FCS 원본 라이브러리·분석·gate 편집·합성 및 내보내기 UI.

### `static/i18n.js`
EN/KO 문구 사전 및 화면 번역.

### `static/index.html`
Mouse 앱 DOM, 입력 컨트롤, 스크립트 로딩과 캐시 버전.

### `static/mouse-cemetery.png`
UI 로고·앱 아이콘 이미지.

### `static/portal/app.js`
Portal 세션·앱 메뉴·언어·접근 상태 UI.

### `static/portal/bridge.js`
포털과 자식 앱 간 언어·도구 메뉴 연결.

### `static/portal/frame.css`
Portal 안에 표시되는 앱 프레임의 스타일.

### `static/portal/index.html`
Portal 로그인·앱 선택 화면 DOM.

### `static/portal/omics.png`
UI 로고·앱 아이콘 이미지.

### `static/portal/portal.png`
UI 로고·앱 아이콘 이미지.

### `static/portal/singlecell.png`
UI 로고·앱 아이콘 이미지.

### `static/portal/style.css`
Portal 공통 화면 및 카드·헤더 디자인.

### `static/strategies.js`
Gating 이미지 검색·필터·선택·확대·이동·분류 검토 UI.

### `static/study.js`
실험 유형과 비교군 선택 관련 공통 로직.

### `static/style.css`
공통 디자인 토큰, 반응형 배치, Graph/Gating/Infection·도움말 스타일.

### `static/survival.js`
H2/H3 Kaplan–Meier와 log-rank, ID 표시, 클릭 정보, 명단·CSV/SVG, 계정별 선택 복원.

### `static/tutorial.js`
현재 탭의 단계별 도움말·spotlight·glass overlay·포커스 복원.

## 연구 파일·백업·생성물

- `data/`: 현재 개발 DB, 보존 workbook, FCS 자산, survival JSON. 운영 DB 경로는 `/home/nplab/mouse-sanctuary/data/lab.sqlite`. 코드 배포로 덮어쓰지 않는다.
- `masld_projectdata/`: Exp 2/3/4/5/6/7/8/9/10/13.xlsx 및 Mouse-info.xlsx, 총 11개 원본.
- `archives/`: 이전 원본·FlowJo 프로젝트·seed·변환 보조 파일. 재가져오기 승인 없이 현재 데이터로 취급하지 않는다.
- `backups/`: SQLite 스냅샷과 관련 FCS 자산·manifest, 기능 수정 전 코드 사본. 실시간 DB는 SQLite backup 방식으로만 일관성 있게 복제한다.
- `logs/`: 서비스·백업 기록. `.venv/`, `.fcs-venv/`, `__pycache__/`, `.git/`는 실행환경/캐시/버전관리 내부다.
- `vendor/`: 동봉 xlrd 의존성. 각 파일은 전체 목록에서 확인 가능.
- 로컬 전체 파일별 위치·크기·역할: `outputs/project-file-inventory-20261130.tsv`. 연구 원본명과 장치 전용 경로가 포함되어 Git 제외 위치에 보관한다. 의존성 환경·캐시·.git 내부 파일은 목록에서 제외한다. 파일 본문·DB 값·암호·키는 포함하지 않는다.

## 문서 갱신 주의

ERD/파일 지도를 갱신해도 실행 코드·원본·DB를 바꾸지 않는다. 운영 배포 여부는 git 상태나 개발 테스트 통과만으로 단정하지 않는다. 과거 AGENTS 기록의 134 measured/49 unmeasured는 당시 값이며 현재 DB 수치로 사용하지 않는다.

## 연결된 외부 경로

심볼릭 링크는 링크 위치만 조사하고 대상 내부를 중복 순회하지 않았다. 전체 파일 목록은 프로젝트 안의 일반 파일 기준이다.

- `archives/MouseSanctuary/data/fcs/staging/759d67071a0de26b3e554994ee890385` → `../../../../../data/fcs/objects/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639`
- `archives/MouseSanctuary/data/fcs/staging/55dea7c5462699f864b9c59f1a8c538d` → `../../../../../data/fcs/objects/33c13cd65cf02ebb6586d21001668a6d08987802fdc459d3cbf950e215af9afe`
- `archives/MouseSanctuary/data/fcs/staging/12505549d365d402a4242db91f0cbb79` → `../../../../../data/fcs/objects/24b7a7b1eebcfac93c384164fcdade687cc862f96a67e7b9b0d4c1b3185cace9`
- `archives/MouseSanctuary/data/fcs/staging/17b417485262c14716b8a21fe050b255` → `../../../../../data/fcs/objects/b4165d490ab88f880f34721eb4800e445569e610dd05f7f572e001a4428221f9`
- `archives/MouseSanctuary/data/fcs/staging/6bd3a08e98a3a5df8ab6d51e6a5a31c1` → `../../../../../data/fcs/objects/117ec7caa9b53ec937a56e03ea0ab86025e518b31106180f83d11c735ddf9ddc`
- `archives/MouseSanctuary/data/fcs/staging/c9df28e28d03bc38ebb9edb547e1ce6b` → `../../../../../data/fcs/objects/0059a05f2c8a3b4ab635598c1bba1054177aeafc5ca9f1c0e70ffd842edaf4ec`
- `archives/MouseSanctuary/data/fcs/staging/1551bd9a59ea9595d43dfd2f0a97261d` → `../../../../../data/fcs/objects/a0825eedce72f1d3e4c1340611c0bc3b30a43b0da311aa1869a612e18ef3d43f`
- `archives/MouseSanctuary/data/fcs/staging/81ab6f0cc12fe185b758b628fc4a2d2c` → `../../../../../data/fcs/objects/aeb6361d38d2a9c1a5bda2cb89b0374324fa6134529422dd559c6200acca7e68`
- `archives/MouseSanctuary/data/fcs/staging/fbd4f19d2d9a2119336979991adceb3e` → `../../../../../data/fcs/objects/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639`
- `archives/MouseSanctuary/data/fcs/staging/a69c7b0b0ac1ef1b9fec33718968eadb` → `../../../../../data/fcs/objects/33c13cd65cf02ebb6586d21001668a6d08987802fdc459d3cbf950e215af9afe`
- `archives/MouseSanctuary/data/fcs/staging/58df22d818df361075adb365e6c91ccf` → `../../../../../data/fcs/objects/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639`
- `archives/MouseSanctuary/data/fcs/staging/cc7e71a5013adaaf419130e66f518193` → `../../../../../data/fcs/objects/4767b4b32ff2de877e9bd3f584890033676fb6c47596c1e1ee13cd4fb78f8639`
- `archives/MouseSanctuary/data/fcs/staging/c5dad5b4c1fa5fd32abf1c269160ccdd` → `../../../../../data/fcs/objects/b0f69c6a9c970ecc82bb68c135b24680889b357bb694da5e2fdfc6201c371e91`
- `archives/MouseSanctuary/data/fcs/objects/33c13cd65cf02ebb6586d21001668a6d08987802fdc459d3cbf950e215af9afe` → `../../../../../data/fcs/objects/33c13cd65cf02ebb6586d21001668a6d08987802fdc459d3cbf950e215af9afe`
- `archives/MouseSanctuary/data/fcs/objects/117ec7caa9b53ec937a56e03ea0ab86025e518b31106180f83d11c735ddf9ddc` → `../../../../../data/fcs/objects/117ec7caa9b53ec937a56e03ea0ab86025e518b31106180f83d11c735ddf9ddc`
- `archives/MouseSanctuary/data/fcs/objects/a0825eedce72f1d3e4c1340611c0bc3b30a43b0da311aa1869a612e18ef3d43f` → `../../../../../data/fcs/objects/a0825eedce72f1d3e4c1340611c0bc3b30a43b0da311aa1869a612e18ef3d43f`
- `archives/MouseSanctuary/data/fcs/objects/4767b4b32ff2de877e9bd3f584890033676fb6c47596c1e1ee13cd4fb78f8639` → `../../../../../data/fcs/objects/4767b4b32ff2de877e9bd3f584890033676fb6c47596c1e1ee13cd4fb78f8639`
- `archives/MouseSanctuary/data/fcs/objects/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639` → `../../../../../data/fcs/objects/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639`
- `archives/MouseSanctuary/data/fcs/objects/24b7a7b1eebcfac93c384164fcdade687cc862f96a67e7b9b0d4c1b3185cace9` → `../../../../../data/fcs/objects/24b7a7b1eebcfac93c384164fcdade687cc862f96a67e7b9b0d4c1b3185cace9`
- `archives/MouseSanctuary/data/fcs/objects/0059a05f2c8a3b4ab635598c1bba1054177aeafc5ca9f1c0e70ffd842edaf4ec` → `../../../../../data/fcs/objects/0059a05f2c8a3b4ab635598c1bba1054177aeafc5ca9f1c0e70ffd842edaf4ec`
- `archives/MouseSanctuary/data/fcs/objects/aeb6361d38d2a9c1a5bda2cb89b0374324fa6134529422dd559c6200acca7e68` → `../../../../../data/fcs/objects/aeb6361d38d2a9c1a5bda2cb89b0374324fa6134529422dd559c6200acca7e68`
- `archives/MouseSanctuary/data/fcs/objects/b0f69c6a9c970ecc82bb68c135b24680889b357bb694da5e2fdfc6201c371e91` → `../../../../../data/fcs/objects/b0f69c6a9c970ecc82bb68c135b24680889b357bb694da5e2fdfc6201c371e91`
- `archives/MouseSanctuary/data/fcs/objects/b4165d490ab88f880f34721eb4800e445569e610dd05f7f572e001a4428221f9` → `../../../../../data/fcs/objects/b4165d490ab88f880f34721eb4800e445569e610dd05f7f572e001a4428221f9`
- `archives/MouseSanctuary/data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/request.json` → `../../../../../../../data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/request.json`
- `archives/MouseSanctuary/data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/result.json` → `../../../../../../../data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/result.json`
- `archives/MouseSanctuary/data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/masks.npy` → `../../../../../../../data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/events.npy` → `../../../../../../../data/fcs/runs/a837f64249c7245ba102922201e79a35/46981204817f9ebb/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/b1a18a4afb26a93a817eefd0b5ad4b70/fd273aa32a7f9098/request.json` → `../../../../../../../data/fcs/runs/b1a18a4afb26a93a817eefd0b5ad4b70/fd273aa32a7f9098/request.json`
- `archives/MouseSanctuary/data/fcs/runs/b1a18a4afb26a93a817eefd0b5ad4b70/fd273aa32a7f9098/error.json` → `../../../../../../../data/fcs/runs/b1a18a4afb26a93a817eefd0b5ad4b70/fd273aa32a7f9098/error.json`
- `archives/MouseSanctuary/data/fcs/runs/b1a18a4afb26a93a817eefd0b5ad4b70/fd273aa32a7f9098/worker.log` → `../../../../../../../data/fcs/runs/b1a18a4afb26a93a817eefd0b5ad4b70/fd273aa32a7f9098/worker.log`
- `archives/MouseSanctuary/data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/request.json` → `../../../../../../../data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/request.json`
- `archives/MouseSanctuary/data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/result.json` → `../../../../../../../data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/result.json`
- `archives/MouseSanctuary/data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/masks.npy` → `../../../../../../../data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/events.npy` → `../../../../../../../data/fcs/runs/4cb1075acfb405dd95c9ff190762bdd4/a70c522d7156b385/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/request.json` → `../../../../../../../data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/request.json`
- `archives/MouseSanctuary/data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/result.json` → `../../../../../../../data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/result.json`
- `archives/MouseSanctuary/data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/masks.npy` → `../../../../../../../data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/events.npy` → `../../../../../../../data/fcs/runs/8843320228941941ff3dc1fd4a7466a6/0c1e3a698a2b563b/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/request.json` → `../../../../../../../data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/request.json`
- `archives/MouseSanctuary/data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/result.json` → `../../../../../../../data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/result.json`
- `archives/MouseSanctuary/data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/masks.npy` → `../../../../../../../data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/events.npy` → `../../../../../../../data/fcs/runs/31c5a719662e047d2835d35d1d1c6d57/af01ed8f087e37df/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/request.json` → `../../../../../../../data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/request.json`
- `archives/MouseSanctuary/data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/result.json` → `../../../../../../../data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/result.json`
- `archives/MouseSanctuary/data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/masks.npy` → `../../../../../../../data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/events.npy` → `../../../../../../../data/fcs/runs/9bca7b557c1f2d12d336463eb02ba537/694f0cc317d3179b/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/request.json` → `../../../../../../../data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/request.json`
- `archives/MouseSanctuary/data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/result.json` → `../../../../../../../data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/result.json`
- `archives/MouseSanctuary/data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/masks.npy` → `../../../../../../../data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/events.npy` → `../../../../../../../data/fcs/runs/aff0dfb64b84e4b13c1fea5c4b3188f6/7378d4ad5fc3f14b/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/request.json` → `../../../../../../../data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/request.json`
- `archives/MouseSanctuary/data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/result.json` → `../../../../../../../data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/result.json`
- `archives/MouseSanctuary/data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/masks.npy` → `../../../../../../../data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/events.npy` → `../../../../../../../data/fcs/runs/fbe7767c59f79609a4bb2c3938d49657/4e5f40f0e12dbb0b/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/82e1592b053fc5305f98cf35504209ea/666e65fb37866d73/request.json` → `../../../../../../../data/fcs/runs/82e1592b053fc5305f98cf35504209ea/666e65fb37866d73/request.json`
- `archives/MouseSanctuary/data/fcs/runs/82e1592b053fc5305f98cf35504209ea/666e65fb37866d73/error.json` → `../../../../../../../data/fcs/runs/82e1592b053fc5305f98cf35504209ea/666e65fb37866d73/error.json`
- `archives/MouseSanctuary/data/fcs/runs/82e1592b053fc5305f98cf35504209ea/666e65fb37866d73/worker.log` → `../../../../../../../data/fcs/runs/82e1592b053fc5305f98cf35504209ea/666e65fb37866d73/worker.log`
- `archives/MouseSanctuary/data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/request.json` → `../../../../../../../data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/request.json`
- `archives/MouseSanctuary/data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/result.json` → `../../../../../../../data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/result.json`
- `archives/MouseSanctuary/data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/masks.npy` → `../../../../../../../data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/events.npy` → `../../../../../../../data/fcs/runs/d6370127031c5bcb87425d7be6047512/623462eb0a2d160d/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/request.json` → `../../../../../../../data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/request.json`
- `archives/MouseSanctuary/data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/result.json` → `../../../../../../../data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/result.json`
- `archives/MouseSanctuary/data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/masks.npy` → `../../../../../../../data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/events.npy` → `../../../../../../../data/fcs/runs/0b0996033ef4f4fbab1406a881a3f0cf/88e3829e86d6abae/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/request.json` → `../../../../../../../data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/request.json`
- `archives/MouseSanctuary/data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/result.json` → `../../../../../../../data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/result.json`
- `archives/MouseSanctuary/data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/masks.npy` → `../../../../../../../data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/events.npy` → `../../../../../../../data/fcs/runs/ec435f99903e453e0816a16584d85979/50324c470e2ee23d/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/request.json` → `../../../../../../../data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/request.json`
- `archives/MouseSanctuary/data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/result.json` → `../../../../../../../data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/result.json`
- `archives/MouseSanctuary/data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/masks.npy` → `../../../../../../../data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/events.npy` → `../../../../../../../data/fcs/runs/2306d90685b1376c96e4326fd6ccd4db/74134f2bfebb7aa9/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/request.json` → `../../../../../../../data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/request.json`
- `archives/MouseSanctuary/data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/result.json` → `../../../../../../../data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/result.json`
- `archives/MouseSanctuary/data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/masks.npy` → `../../../../../../../data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/events.npy` → `../../../../../../../data/fcs/runs/172f56dd770352bf48f6d858533a2450/ce615b95bf369e47/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/request.json` → `../../../../../../../data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/request.json`
- `archives/MouseSanctuary/data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/result.json` → `../../../../../../../data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/result.json`
- `archives/MouseSanctuary/data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/masks.npy` → `../../../../../../../data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/events.npy` → `../../../../../../../data/fcs/runs/61d54a0a4786b71e171b88b17bfcb61a/36f3805f57962056/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/request.json` → `../../../../../../../data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/request.json`
- `archives/MouseSanctuary/data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/result.json` → `../../../../../../../data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/result.json`
- `archives/MouseSanctuary/data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/masks.npy` → `../../../../../../../data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/events.npy` → `../../../../../../../data/fcs/runs/bb2ade110d3094711300ffcb5dbe86fe/0f5bacdd47d00fbe/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/request.json` → `../../../../../../../data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/request.json`
- `archives/MouseSanctuary/data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/result.json` → `../../../../../../../data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/result.json`
- `archives/MouseSanctuary/data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/masks.npy` → `../../../../../../../data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/events.npy` → `../../../../../../../data/fcs/runs/578d2e57300370b890b398cb6abd8a4f/65f5d30ca6b90ac7/events.npy`
- `archives/MouseSanctuary/data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/request.json` → `../../../../../../../data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/request.json`
- `archives/MouseSanctuary/data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/result.json` → `../../../../../../../data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/result.json`
- `archives/MouseSanctuary/data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/masks.npy` → `../../../../../../../data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/masks.npy`
- `archives/MouseSanctuary/data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/events.npy` → `../../../../../../../data/fcs/runs/c5fb626aabf708c5541cfd7f4ce10e8c/36f9b3ea10f9272b/events.npy`
- `archives/MouseSanctuary/data/fcs/mirror/33c13cd65cf02ebb6586d21001668a6d08987802fdc459d3cbf950e215af9afe` → `../../../../../data/fcs/mirror/33c13cd65cf02ebb6586d21001668a6d08987802fdc459d3cbf950e215af9afe`
- `archives/MouseSanctuary/data/fcs/mirror/117ec7caa9b53ec937a56e03ea0ab86025e518b31106180f83d11c735ddf9ddc` → `../../../../../data/fcs/mirror/117ec7caa9b53ec937a56e03ea0ab86025e518b31106180f83d11c735ddf9ddc`
- `archives/MouseSanctuary/data/fcs/mirror/a0825eedce72f1d3e4c1340611c0bc3b30a43b0da311aa1869a612e18ef3d43f` → `../../../../../data/fcs/mirror/a0825eedce72f1d3e4c1340611c0bc3b30a43b0da311aa1869a612e18ef3d43f`
- `archives/MouseSanctuary/data/fcs/mirror/4767b4b32ff2de877e9bd3f584890033676fb6c47596c1e1ee13cd4fb78f8639` → `../../../../../data/fcs/mirror/4767b4b32ff2de877e9bd3f584890033676fb6c47596c1e1ee13cd4fb78f8639`
- `archives/MouseSanctuary/data/fcs/mirror/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639` → `../../../../../data/fcs/mirror/f31ac54e803ede03626c24ecd9566138a7da2835e5658fa46ec235ee1b4fb639`
- `archives/MouseSanctuary/data/fcs/mirror/24b7a7b1eebcfac93c384164fcdade687cc862f96a67e7b9b0d4c1b3185cace9` → `../../../../../data/fcs/mirror/24b7a7b1eebcfac93c384164fcdade687cc862f96a67e7b9b0d4c1b3185cace9`
- `archives/MouseSanctuary/data/fcs/mirror/0059a05f2c8a3b4ab635598c1bba1054177aeafc5ca9f1c0e70ffd842edaf4ec` → `../../../../../data/fcs/mirror/0059a05f2c8a3b4ab635598c1bba1054177aeafc5ca9f1c0e70ffd842edaf4ec`
- `archives/MouseSanctuary/data/fcs/mirror/aeb6361d38d2a9c1a5bda2cb89b0374324fa6134529422dd559c6200acca7e68` → `../../../../../data/fcs/mirror/aeb6361d38d2a9c1a5bda2cb89b0374324fa6134529422dd559c6200acca7e68`
- `archives/MouseSanctuary/data/fcs/mirror/b0f69c6a9c970ecc82bb68c135b24680889b357bb694da5e2fdfc6201c371e91` → `../../../../../data/fcs/mirror/b0f69c6a9c970ecc82bb68c135b24680889b357bb694da5e2fdfc6201c371e91`
- `archives/MouseSanctuary/data/fcs/mirror/b4165d490ab88f880f34721eb4800e445569e610dd05f7f572e001a4428221f9` → `../../../../../data/fcs/mirror/b4165d490ab88f880f34721eb4800e445569e610dd05f7f572e001a4428221f9`
