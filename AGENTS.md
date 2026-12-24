# LSR Menstruation 작업 지침

이 파일은 저장소 전체에 적용된다. 새 작업을 시작할 때는 먼저 `git status --short --branch`와 최근 커밋을 확인하고, 아래 문서 중 현재 작업에 필요한 것만 읽는다. 문서의 현재 상태 정보는 오래되었을 수 있으므로 항상 실제 코드와 Git 상태를 우선한다.

## 문서 라우팅

- 기능, 데이터 모델, 계산식, 엔티티 구조를 변경할 때: `docs/PROJECT_CONTEXT.md`
- 테스트, Home Assistant 검증, 버전 변경, HACS 또는 GitHub 릴리스를 할 때: `docs/DEVELOPMENT.md`
- 이전 작업을 이어가거나 현재 상태와 남은 일을 파악할 때: `docs/HANDOFF.md`
- 사용자 설치·사용법을 바꿀 때: `README.md`
- 한국어 또는 영어 UI 문구를 바꿀 때: `custom_components/menstruation/translations/ko.json`과 `en.json`을 함께 확인
- 예측 계산을 바꿀 때: `custom_components/menstruation/model.py`와 `tests/test_model.py`를 함께 확인

## 프로젝트 규칙

- Home Assistant용 로컬 `config_entry` 통합이며 HACS 사용자 저장소 설치를 지원한다.
- 생리 기록은 Home Assistant의 `.storage`에만 저장하며 외부 서비스로 전송하지 않는다.
- 예측값은 달력 기반 추정치다. 의료 조언이나 피임 수단으로 표현하지 않는다.
- 프로필 하나당 Home Assistant 기기 하나라는 구조를 유지한다.
- 캘린더는 표준 `calendar.*` 엔티티를 사용한다. 별도 프런트엔드 카드가 있다고 가정하지 않는다.
- Home Assistant 이벤트 루프 전용 API를 호출하는 dispatcher/event 리스너는 `@callback` 또는 coroutine으로 명확히 분류한다. 특히 `_handle_update()` 계열의 데코레이터를 제거하지 않는다.
- 엔티티를 추가하거나 translation key를 변경하면 영어와 한국어 번역을 같이 갱신한다.
- all-day `CalendarEvent.end`는 배타적(exclusive) 종료일이다. 내부 생리·가임기 계산의 종료일은 포함(inclusive) 기준이므로 변환 시 하루를 더한다.
- 현재 진행 중인 생리는 `PeriodRecord(ongoing=True)`로 표현한다. `end is None`만으로 진행 중 여부를 판단하지 않는다. 과거 저장 형식과의 호환성 때문이다.
- 기능과 무관한 리팩터링은 섞지 않는다. 기존 프로필, 엔티티 unique ID, 저장 키를 깨는 변경은 명시적인 마이그레이션 없이는 하지 않는다.

## 기본 작업 순서

1. 실제 진입점과 관련 테스트를 확인한다.
2. 가장 작은 완전한 변경을 적용한다.
3. 최종 diff를 검토하고 작업에 비례한 검증을 실행한다.
4. 릴리스가 요청된 경우에만 버전 변경, 커밋, 푸시, GitHub Release를 진행한다.
5. 장기 작업, 중요한 결정, 미해결 문제가 생기면 `docs/HANDOFF.md`를 짧게 갱신한다.

사용자에게는 기본적으로 한국어로 보고하고, 코드·식별자·커밋 메시지는 저장소의 기존 영어 관례를 따른다.
