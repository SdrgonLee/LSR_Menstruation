# 개발 및 릴리스

## 저장소와 버전

- GitHub: `https://github.com/SdrgonLee/LSR_Menstruation`
- 기본 브랜치: `main`
- 통합 버전: `custom_components/menstruation/manifest.json`의 `version`
- HACS 메타데이터: `hacs.json` (최소 Home Assistant 2025.8.0)
- GitHub Actions: `.github/workflows/validate.yml`

릴리스 태그와 제목은 `vX.Y.Z`, manifest 값은 `X.Y.Z` 형식을 사용한다.

## 로컬 검증

테스트는 Home Assistant 패키지 없이 표준 라이브러리 `unittest`로 실행한다. runtime과 calendar 테스트는 `tests/integration_support.py`의 가벼운 Home Assistant stub을 사용한다.

```powershell
python -B -m unittest discover -s tests -v
python -B -m compileall -q custom_components tests
git diff --check
```

`pytest`나 Home Assistant 패키지를 가정하지 않는다. 실제 엔티티 수명주기, 옵션 flow UI, 프런트엔드 렌더링은 위 테스트만으로 검증되지 않으므로 관련 변경은 Home Assistant에서 수동 확인한다.

## 변경별 확인 항목

### 계산 또는 저장

- `tests/test_model.py`에 정상 경계와 실패 경계를 추가한다.
- 기존 storage version과 이전 레코드 형식을 읽을 수 있는지 확인한다.
- 실제 생리 기록과 예측 기록을 혼동하지 않는지 확인한다.
- 평균 주기는 최근 유효 간격 6개, 0.5 올림, 측정값 없을 때 fallback인지 확인한다.

### 엔티티 또는 UI

- 새 엔티티가 프로필 기기 아래에 연결되는지 확인한다.
- unique ID가 기존 릴리스와 호환되는지 확인한다.
- 영어·한국어 translation key를 같이 갱신한다(`tests/test_translations.py`가 키 일치를 검사).
- 현재 생리 시작일(`period_start`)은 컨트롤 영역에, 과거 기록 날짜는 설정 카테고리에 배치되는지 확인한다.
- 서비스 이름·설명·필드는 `services.yaml`이 아니라 번역 파일의 `services`에 둔다.
- 예외 메시지는 `ServiceValidationError`의 `translation_key`로 전달하고 `exceptions` 번역을 갱신한다.

### 캘린더

- 월간 기본 캘린더에서 all-day 종료일이 하루 밀리지 않는지 확인한다.
- 배란일에 가임기 이벤트가 겹치지 않는지 확인한다.
- 네 캘린더의 색상과 번역 제목을 확인한다(캘린더 색상은 HA 2026.2+에서 적용).
- 오래된 마지막 기록만 있어도 예측/가임기 캘린더가 현재·미래 60구간을 표시하는지 확인한다.

### 비동기 처리

- dispatcher나 event helper에 전달하는 동기 리스너가 `@callback`인지 확인한다.
- async API를 executor thread에서 호출하지 않는다.
- 자정 00:00:05 갱신 후 `homeassistant.helpers.frame` 또는 `homeassistant.util.logging` 오류가 없는지 확인한다.
- 옵션 저장은 `OptionsFlowWithReload`로 한 번만 reload되는지 확인한다.

## Home Assistant 수동 점검

1. HACS에서 새 버전을 설치한다.
2. Home Assistant를 재시작한다.
3. 기존 프로필과 기록이 유지되는지 확인한다.
4. 컨트롤의 **생리 시작일** 기본값이 오늘인지 확인한다.
5. 오늘 **생리 시작**을 누르면 `생리 중`이 켜지고 시작 버튼이 비활성화되며 종료 버튼이 활성화되는지 확인한다.
6. 생리 종료 후 버튼 상태가 반대로 전환되는지 확인한다.
7. 어제 또는 이틀 전 날짜를 **생리 시작일**로 선택하고 **생리 시작**을 누르면 선택일부터 진행 중 기록이 생기고, 기록 캘린더가 오늘까지 이어지는지 확인한다. 시작 직후 날짜가 오늘로 초기화되는지도 확인한다.
8. 과거 기록 기본값이 어제 종료된 완료 기간인지 확인하고, 미래 종료일이 거부되는지 확인한다.
9. 진행 중 생리와 같은 시작일로 과거 기록 저장을 시도하면 오류가 나고 진행 중 기록이 유지되는지 확인한다.
10. 15일을 초과한 진행 중 생리를 종료하려 하면 오류가 나는지 확인한다.
11. 과거 날짜 입력과 저장 버튼으로 완료 기록을 추가·교체하고, 기본 캘린더에서 실제/예상 생리, 가임기, 배란일을 확인한다.
12. `menstruation.delete_period`로 기록을 삭제하고, 프로필 제거 후 `.storage/menstruation.<entry_id>`가 정리되는지 확인한다.
13. 날짜 경계를 다룬 변경이면 다음 자정 갱신 또는 시간 조작이 가능한 테스트 환경에서 갱신을 확인한다.

## 릴리스 절차

릴리스는 사용자가 명시적으로 요청했을 때만 수행한다.

1. `git status --short --branch`로 사용자 변경과 작업 범위를 확인한다.
2. manifest 버전을 올리고 사용자 문서가 바뀌면 `README.md`도 갱신한다.
3. 관련 테스트, compile 검사, `git diff --check`를 실행한다.
4. 최종 diff에서 의도한 파일만 변경됐는지 확인한다.
5. 영어 커밋 메시지로 커밋하고 `main`에 push한다.
6. GitHub Actions의 Unit tests, Hassfest, HACS validation 결과를 확인한다.
7. 세 검증이 통과한 뒤 GitHub Release `vX.Y.Z`를 게시한다.
8. 릴리스 노트에 변경점, 데이터 마이그레이션 여부, HACS 업데이트 후 재시작 필요 여부를 적는다.

`gh`가 인증되어 있다면 다음 형태를 사용할 수 있지만, 실행 전 저장소와 버전을 다시 확인한다.

```powershell
gh run list --repo SdrgonLee/LSR_Menstruation --limit 5
gh release create vX.Y.Z --repo SdrgonLee/LSR_Menstruation --target main --title "vX.Y.Z" --notes "..."
```

## CI 참고 사항

GitHub Actions는 push, pull request, 매일 예약 실행, 수동 실행에서 다음을 검사한다.

- 단위 테스트 (`python3 -B -m unittest discover -s tests -v`)
- Home Assistant Hassfest
- HACS integration validation

검증 job의 성공 여부와 annotation은 별개로 확인한다. 2026-12-21 기준으로 `async_setup`이 있는 통합에 `CONFIG_SCHEMA`가 없다는 Hassfest annotation이 알려진 후속 정리 후보이며, 검증 job 자체는 성공했다. 수정할 때는 config-entry-only 통합에 맞는 Home Assistant 공식 schema helper를 확인한 뒤 별도 변경으로 처리한다.
