# delo-gen

DELO 콘텐츠 생성 작업(그림·목소리·움직이는 영상·음악)만 돌리는 공개 저장소입니다.
공개 저장소는 GitHub Actions 실행 시간이 무료라서, 비공개 저장소(nb08-pipeline)의 무료 2,000분을 주문 처리에 남겨 두려고 분리했습니다.

- 이 저장소에는 생성 프로그램(tools/)과 실행 설정(.github/workflows/)만 둡니다.
- 손님 정보·생년월일·사주 계산·리포트 내용은 절대 넣지 않습니다.
- 사양(art/*.json)과 원본 그림은 실행할 때 비공개 저장소에서 읽기 전용 토큰(PIPE_READ_TOKEN)으로 가져옵니다.
- 실행은 workflow_dispatch(저장소 권한이 있는 사람)로만 됩니다. 풀 리퀘스트로는 실행되지 않습니다.
- 비밀값: GEMINI_API_KEY, PIPE_READ_TOKEN (Settings → Secrets)
