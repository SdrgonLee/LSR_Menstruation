# 작업 인수인계

이 문서는 새 채팅이나 중단된 작업을 빠르게 재개하기 위한 짧은 상태 기록이다. 실제 Git 상태와 코드가 우선이며, 재개 시 반드시 다시 확인한다.

## 재개 체크

```powershell
git status --short --branch
git log -5 --oneline --decorate
Get-Content -Raw custom_components/menstruation/manifest.json
```

현재 요청에 따라 `AGENTS.md`의 문서 라우팅에서 필요한 문서를 선택한다. 이미 완료된 검사는 코드나 환경이 바뀌어 결과가 달라질 수 있을 때만 다시 실행한다.

## 확인된 기준 상태

- 확인일: 2026-12-25 (Asia/Seoul)
- 브랜치: `main`, 이전 기준 커밋: `83950e4 Fix hassfest config schema and manifest ordering` (`v0.2.0`)
- manifest 버전: `0.2.1` (`v0.2.1` 릴리스)
- 공개 저장소: `SdrgonLee/LSR_Menstruation`
- GitHub Actions `Validate`: 활성 상태. Unit tests, Hassfest, HACS validation을 실행한다.

## v0.2.1에 포함된 변경

- 통합 브랜드 아이콘을 플랫 스타일로 교체했다. 단색 로즈 타일(`#D81B60`)에 흰색 순환 화살표와 물방울만 사용하고 그라데이션·광택·테두리 효과를 제거했다.
- `brand/icon.png`(256×256), `brand/icon@2x.png`(512×512)은 투명 배경 PNG이며, 편집 가능한 벡터 원본 `brand/icon.svg`를 추가했다.

## v0.2.0에 포함된 변경

- 과거 기록 폼 기본값을 어제 종료된 완료 기간으로 변경하고, 종료일 미래·역순·15일 초과를 모델과 runtime에서 거부한다. 시작일 변경 시 기간을 유지하되 종료일을 오늘로 제한한다.
- 진행 중 기록은 과거 기록 저장으로 덮어쓸 수 없고, 진행 중 종료도 15일 한도를 검증한다.
- 현재 생리 시작일을 최대 14일 전까지 선택하는 `period_start` date 엔티티를 추가했다. `생리 시작`은 선택일로 진행 중 기록을 만들고 시작·종료 후 선택값을 오늘로 초기화하며, 버튼 시점에 다시 검증한다.
- 프로필 삭제 시 `async_remove_entry()`가 `.storage/menstruation.{entry_id}`를 제거한다.
- 옵션 flow를 `OptionsFlowWithReload`로 전환해 update listener와 이중 reload를 제거했다. 최소 HA 버전을 `hacs.json`에 `2025.8.0`으로 선언했다.
- 평균 주기를 반올림(0.5 올림)으로 바꾸고, 유효 간격이 없으면 `average_cycle_length` 센서를 `unknown`으로 표시한다. `records_used`는 실제 계산 사용 기록 수로 수정했다.
- 예측/가임기 캘린더가 오래된 기록에서도 오늘 기준 현재·다음 주기부터 60개 구간을 생성하도록 바꿨다.
- 서비스 이름·설명·필드는 번역 파일 `services`로, 검증 오류는 `exceptions` 번역 키로, 센서 면책 문구는 언어별로 현지화했다.
- 모델·runtime·calendar·sensor·번역 테스트를 추가·확장했고 CI에 Unit tests job을 추가했다.
- README, PROJECT_CONTEXT, DEVELOPMENT, HANDOFF 문서와 프로젝트 작업 지침을 함께 정리했다.

## 검증 상태

- `python -B -m unittest discover -s tests -v`: 44개 모두 통과 (Home Assistant stub 사용, 실제 HA 패키지 불필요)
- `python -m compileall -q custom_components tests`: 통과
- `git diff --check`: 통과
- 실제 Home Assistant 런타임, 기기 페이지 UI, 옵션 flow reload 1회, 서비스 번역 표시는 이 개발 환경에 HA가 없어 미확인이다. HACS 업데이트 후 실제 HA에서 확인한다.
- 0.2.0에서 `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)`를 추가해 기존 Hassfest `CONFIG_SCHEMA` annotation도 정리했다.

## 알려진 후속 후보

- 실제 HA에서 새 `period_start` date 엔티티가 컨트롤 영역에 표시되는지, 뒤늦은 시작일 선택 후 시작·종료·자정 롤오버가 기대대로 동작하는지 수동 확인한다.

## 이 문서를 갱신할 때

다음 중 하나가 생기면 이 문서를 짧게 수정한다.

- 활성 작업이 다음 채팅으로 넘어감
- 저장 형식, 엔티티 unique ID, 계산 규칙 같은 중요한 결정이 바뀜
- 새 릴리스가 게시됨
- 재현 가능한 미해결 버그나 외부 blocker가 생김

원시 로그, 토큰, 개인 데이터, 일회성 명령 출력은 이 문서에 저장하지 않는다.
