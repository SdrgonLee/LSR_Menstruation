# 프로젝트 맥락

## 목적

`menstruation`은 Home Assistant 안에서 생리 기록을 로컬로 저장하고 다음 생리, 가임기, 배란일을 달력 기반으로 추정하는 커스텀 통합이다. 한 설정 항목(config entry)이 한 프로필이며, 각 프로필은 Home Assistant 기기 하나로 표시된다.

예측은 의료 정보가 아니며 피임 목적으로 사용할 수 없다. 이 고지는 UI와 README에서 유지해야 한다.

## 사용자 흐름

### 현재 생리 기록

1. 기기 페이지의 컨트롤에서 **생리 시작일**을 선택한다. 기본값은 오늘이며 오늘로부터 최대 14일 전까지 선택할 수 있다.
2. **생리 시작** 버튼을 누르면 선택한 시작일(또는 오늘)로 `PeriodRecord(start=selected, ongoing=True)`가 저장된다.
3. 시작일 선택값은 시작 직후 오늘로 초기화되고, 시작 버튼은 비활성화되며 종료 버튼은 활성화된다.
4. **생리 종료**를 누르면 같은 기록이 `PeriodRecord(start, end=today)`로 교체된다. 종료 결과가 15일을 초과하면 오류로 거부된다.

- 오늘로 명시 선택한 시작일은 저장된 override를 지우므로 자정마다 오늘 날짜를 따라간다.
- 과거 날짜 override는 시작하거나 종료할 때까지 유지된다. 버튼을 누르는 시점에 선택일이 14일보다 오래됐으면 거부된다.
- 이미 진행 중인 생리가 있으면 새로 시작할 수 없다.
- 시작일과 같은 날짜의 완료된 기록이 있으면 진행 중 기록으로 교체된다. 진행 중 기록 자체는 과거 기록 폼이나 `record_period`로 교체할 수 없다.

### 과거 생리 기록

1. 설정 카테고리의 과거 생리 시작일과 종료일을 선택한다. 기본값은 어제 종료된 기본 기간 길이의 완료된 기간이다.
2. 시작일을 바꾸면 현재 기간 길이를 유지하되 종료일이 오늘을 넘지 않도록 오늘로 제한한다.
3. 선택한 생리 기간 저장 버튼을 누른다.

- 시작일은 미래일 수 없고, 종료일은 미래이거나 시작일보다 빠를 수 없으며, 기록 기간은 15일을 초과할 수 없다.
- 같은 시작일의 완료된 기존 기록은 교체된다.
- 진행 중인 기록과 시작일이 같은 경우에는 덮어쓰지 않고 오류를 반환한다.
- 서비스 액션 `menstruation.record_period`와 `menstruation.delete_period`도 같은 runtime을 사용한다.

### 기록 삭제·정리

- 기기 UI에는 기록 전체 목록이나 삭제 버튼을 두지 않고 서비스 액션으로 삭제한다.
- `menstruation.delete_period`는 시작일이 같은 기록을 삭제하고, 없으면 오류를 반환한다.
- 프로필(config entry)을 제거하면 `async_remove_entry()`가 해당 프로필의 `.storage` 기록을 삭제한다. Home Assistant 백업은 별도로 유지된다.

## 프로필당 엔티티

현재 프로필 하나당 총 17개 엔티티가 생성된다.

| 플랫폼 | 수 | 역할 |
| --- | ---: | --- |
| `sensor` | 5 | 다음 생리, 배란일, 가임기 시작/종료, 평균 주기 |
| `binary_sensor` | 2 | 생리 중, 예상 가임기 여부 |
| `calendar` | 4 | 실제 생리, 예상 생리, 가임기, 배란일 |
| `date` | 3 | 현재 생리 시작일 선택, 과거 기록 시작일/종료일 |
| `button` | 3 | 생리 시작, 생리 종료, 과거 기록 저장 |

모든 엔티티는 `MenstruationEntity`를 통해 같은 프로필 기기에 연결되고, unique ID는 `{entry_id}_{key}` 형식을 사용한다.

- 새 `period_start` date 엔티티는 `EntityCategory.CONFIG`를 사용하지 않으므로 기기 페이지의 컨트롤 영역에 표시된다.
- 과거 기록용 `record_start`, `record_end`는 설정 카테고리에 유지한다.
- `average_cycle_length` 센서는 유효한 주기 간격이 없을 때 `unknown`이며 `intervals_used`, `configured_default` 속성을 제공한다.
- `next_period` 센서의 `records_used`는 평균 계산에 실제로 사용된 고유 시작일 수다.

## 주요 파일

- `__init__.py`: 서비스 등록, config-entry-only `CONFIG_SCHEMA`, config entry 수명주기, 프로필 삭제 시 저장소 정리, 매일 00:00:05 갱신
- `runtime.py`: 프로필별 상태, `.storage` 영속화, 시작일 선택, 기록 변경과 dispatcher 알림
- `model.py`: Home Assistant에 의존하지 않는 데이터 모델, 검증, 계산 함수
- `entity.py`: 기기 연결, 공통 dispatcher 리스너, 언어 코드 helper
- `sensor.py`, `binary_sensor.py`: 계산 결과와 오늘 상태
- `date.py`, `button.py`: 현재/과거 생리 입력 UI
- `calendar.py`: 네 개의 표준 read-only 캘린더
- `config_flow.py`: 프로필 생성과 `OptionsFlowWithReload` 기반 옵션 변경
- `translations/*.json`: 영어·한국어 UI 번역(엔티티, 옵션, 예외, 서비스 포함)
- `tests/`: Home Assistant 패키지 없이 실행되는 모델·runtime·calendar·번역 테스트

## 저장 형식

프로필별 저장 키는 `menstruation.{entry_id}`이고 storage version은 1이다.

```json
{
  "records": [
    {
      "start": "2026-08-01",
      "end": "2026-08-05",
      "ongoing": false
    }
  ]
}
```

- `start`: 필수 ISO 날짜
- `end`: 종료된 기록의 ISO 날짜, 없을 수 있음
- `ongoing`: 현재 진행 중인 기록 여부
- 이전 저장 데이터에 `ongoing`이 없으면 `False`로 읽는다.
- 같은 시작일의 완료된 기록은 새 과거 입력으로 교체한다.
- 시작일은 미래일 수 없고, 종료일은 미래이거나 시작일보다 빠를 수 없으며 기록 기간은 15일을 초과할 수 없다.
- 현재 생리 시작일은 오늘 또는 최대 14일 전까지 선택할 수 있다. 이는 오늘 종료 시 15일 한도를 넘지 않기 위한 범위다.
- 진행 중 기록 종료도 15일 한도를 검증한다. 한도를 넘긴 진행 중 기록은 `delete_period` 등으로 정리해야 한다.

## 계산 규칙

- 유효 주기 간격: 연속 시작일 사이 15~60일
- 평균 주기: 최근 유효 간격 최대 6개의 산술평균을 반올림(0.5는 올림)
- 측정 평균이 없을 때: 예측 계산은 프로필 기본 주기(기본 28일) 사용, `average_cycle_length` 센서는 `unknown`
- 생리 기간 기본값: 5일
- 배란일: 예상 생리 시작일에서 황체기 길이(기본 14일)를 뺀 날짜
- 가임기: 배란일 5일 전부터 1일 후까지
- 예측 생리와 가임기는 오늘 기준 현재 또는 다음 구간과 이후 구간을 반환한다.
- 예측 생리와 가임기 캘린더는 오늘 기준 현재/다음 구간부터 최대 60개 구간을 생성해 오래된 기록만 있어도 비지 않는다.

## 캘린더 결정 사항

- Home Assistant 기본 캘린더와 서드파티 카드가 소비할 수 있는 표준 `calendar.*` 엔티티를 제공한다.
- 배란일은 더 진한 기본 색상을 사용할 수 있도록 가임기와 별도 캘린더다.
- 배란일에는 가임기 이벤트를 겹쳐 표시하지 않는다. `iter_fertile_segments()`가 배란일 전후로 가임기를 분리한다.
- 한국어 시스템에서는 이벤트 제목이 `생리`, `생리 예상`, `가임기`, `배란일`로 표시된다. 다른 미지원 언어는 영어로 fallback한다.
- 내부 범위 종료일은 포함 기준이지만 `CalendarEvent.end`는 배타적이므로 하루를 더해 전달한다.

## 비동기 갱신 및 옵션 규칙

runtime 변경과 자정 갱신은 프로필별 dispatcher signal을 보낸다. signal을 받는 다음 메서드는 Home Assistant 이벤트 루프에서 실행되어야 하므로 `@callback`을 유지한다.

- `MenstruationEntity._handle_update()`
- `PeriodStateButton._handle_update()`
- `MenstruationCalendar._handle_update()`

이 데코레이터가 빠지면 dispatcher가 동기 함수를 executor thread에서 실행하고 `async_write_ha_state()` thread-safety 오류가 엔티티 수만큼 발생한다.

옵션 flow는 `OptionsFlowWithReload`를 상속하고 별도 config entry update listener를 두지 않는다. 프로필 이름은 `async_update_entry(title=...)`로 바꾸고 옵션 데이터는 flow 종료 시 한 번에 저장해 reload가 한 번만 일어나게 한다. 이 때문에 Home Assistant 2025.8 이상이 최소 지원 버전이다.

## 검증 규칙

- `tests/test_model.py`: 검증 경계, 반올림, 평균 계산, 캘린더 생성기
- `tests/test_runtime.py`: 가벼운 HA stub으로 시작일 backdate, 과거 폼, 진행 중 종료 검증, 저장/정리
- `tests/test_calendar.py`: 종료일 배타 처리, 가임기/배란일 분리, 언어 fallback, 오래된 기록의 캘린더 horizon
- `tests/test_translations.py`: 영어·한국어 번역 키 일치, 예외/서비스 키 존재
- CI `.github/workflows/validate.yml`: 단위 테스트, Hassfest, HACS 검증
