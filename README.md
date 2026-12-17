# 메가박스 코엑스 MX4D 예매 오픈 알리미

## 설정 (GitHub Actions)

1. 디스코드 채널 설정 → 연동 → 웹후크 → 새 웹후크 → URL 복사
2. 깃허브에 새 저장소(Public)를 만들고 이 폴더의 파일을 올립니다. `.github/workflows/check.yml` 경로가 그대로여야 합니다.
3. Settings → Secrets and variables → Actions → **Secrets** 에 `DISCORD_WEBHOOK_URL` 등록
4. (선택) 같은 화면의 **Variables** 에 등록
   - `MOVIE_KEYWORDS`: 예) `듄: 파트 3,Dune: Part Three` (비우면 MX4D 전체)
   - `DISCORD_MENTION`: 예) `@everyone` 또는 `<@내_유저_ID>`

## 실행

Actions 탭 → **MX4D 예매 오픈 확인** → **Run workflow** 에서 mode 선택

1. `test`: 디스코드에 메시지가 오는지
2. `dump`: 로그에서 MX4D 회차에 `[MX4D]` 표시가 붙는지
3. `check`: 첫 확인 (이미 열린 항목은 기록만 합니다)
4. `resend`: 실험용. 기록을 비우고 현재 열린 항목을 전부 알림

이후에는 10분 간격 예약으로 자동 실행됩니다.

## 주의

- 예약 실행은 몇 분 이상 늦어질 수 있습니다.
- 공개 저장소는 60일간 활동이 없으면 예약 실행이 꺼집니다. Actions 탭에서 다시 켜면 됩니다.
- 실패하면 Actions 탭에 빨간 표시가 남습니다. 깃허브 알림 설정에서 실패 메일을 켜두세요.
- 비공개 저장소는 무료 실행 시간에 한도가 있으니 `check.yml` 의 주기를 1시간으로 바꾸세요.

## 동작

- 코엑스(`brchNo=1351`)의 열려 있는 날짜를 모두 조회해 MX4D 회차만 고릅니다.
- (날짜, 영화, 포맷) 조합이 처음 나타나면 알립니다. 같은 조합에 회차만 늘어난 경우는 알리지 않습니다.
- MX4D관에서 효과 없이 상영하는 2D 회차도 포함됩니다.
- 처음 실행할 때 이미 열려 있는 항목은 알리지 않고 기록만 합니다.
- 메가박스의 공식 API가 아니므로 사이트가 바뀌면 동작하지 않을 수 있습니다.

## 출처와 라이선스

- [0w0i0n0g0/megabox-open-push](https://github.com/0w0i0n0g0/megabox-open-push) 를 바탕으로 했습니다. 따라서 AGPL-3.0 (`LICENSE`) 입니다.
- 극장별 시간표 요청 형식은 [steam6879/megabox-dolby-alert](https://github.com/steam6879/megabox-dolby-alert) (MIT) 를 참고했습니다.
- 메가박스와 무관한 비공식 도구입니다.
