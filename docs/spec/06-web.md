# 6. 웹 프론트엔드 (`web/`, 트랙 C)

구성
```
web/
├── index.html      # 단일 페이지
├── style.css
├── app.js
└── mock/
    └── result.json # 4장 예시 JSON 그대로
```

요구사항
- 순수 HTML/CSS/JS (빌드 도구, 프레임워크 없음). 모바일 우선 반응형.
- 화면 흐름: **업로드 → 로딩 → 결과**
  1. 업로드: 사진 선택 / 드래그 앤 드롭, 미리보기, 촬영 가이드(README의 촬영 가이드 4항목)
     - 흰 종이 체크박스가 선택되면 분석 요청에 `white_paper=true`를 보낸다.
  2. 로딩: 진행 표시 (수 초)
  3. 결과:
     - 진단 시즌 이름 + 설명
     - `white_balance.cast_warning`이 `true`이면 시즌 이름 아래에 조명 경고 표시
     - 시즌 확률 막대 (4개, 높은 순)
     - 부위별 추출색 스와치 (피부 · 머리 · 눈 · 입술, hex 표시)
     - 특징 요약 (언더톤 / 명도 / 채도 / 대비)
     - `explanation`에 내용이 있으면 진단 해설 표시
     - 베스트 12색, 워스트 6색, 립 4색, 헤어 4색 팔레트
     - 가상 드레이핑 미리보기: 업로드한 사진 아래쪽에 선택한 팔레트 색을 깔아 비교 (색 클릭 시 변경)
     - 다시 하기 버튼
  4. 오류: `ok: false`이면 `message`를 보여주고 업로드 화면으로
- API 호출은 `app.js` 상단 상수로 전환:
  ```js
  // 파일로 직접 열었거나 주소에 ?mock 이 있으면 mock/result.json 사용
  const USE_MOCK = location.protocol === "file:" || new URLSearchParams(location.search).has("mock");
  const API_BASE = "";             // 같은 서버에서 제공될 때는 빈 문자열
  ```
- 시즌 표시 이름: `spring_warm` 봄 웜, `summer_cool` 여름 쿨, `autumn_warm` 가을 웜, `winter_cool` 겨울 쿨
- 특징 표시: warm 웜 / cool 쿨 / neutral 뉴트럴, low 낮음 / medium 중간 / high 높음

