# DDC — HMI 작화 시스템 검토

GreenSCADA 작화(HMI 화면 제작) 가능성을 검토하면서, 각 판단을 **동작하는
코드로 확인한** 기록이다. 문서만 있는 항목과 검증까지 끝난 항목을 구분해
두었다.

> 이 저장소의 샘플은 전부 검토용으로 직접 만든 것이다.
> **실제 GreenSCADA 코드·심볼·도면은 아직 보지 못했다.**

## 한눈에

| 질문 | 답 | 상태 |
|---|---|---|
| 작화가 가능한가 | 가능 | PoC 동작 |
| 우리 심볼 라이브러리를 쓸 수 있나 | SVG면 그대로 | 검증 완료 |
| 작화를 자동 생성할 수 있나 | 가능. LLM은 분류만 | 검증 완료 |
| 실장비에 연결되나 | 가능. 브리지 필수 | 모의 드라이버로 검증 |
| 기존 도면을 참조할 수 있나 | DXF는 가능 | 검증 완료 / DWG 미결 |

## 구성

```
prototype/
  hmi-authoring-poc.html      작화 에디터 PoC (의존성 없는 단일 HTML)
  symbols/                    심볼 라이브러리 (SVG 원본 + library.json)
  drawings/                   샘플 도면 (DXF + 변환된 배경 SVG)
tools/
  gen_screen.py               포인트 리스트 CSV → 화면 JSON
  point_bridge.py             장비(TCP) ↔ 화면(WebSocket) 브리지
  build_symbol_library.py     SVG 폴더 → library.json
  dxf_to_svg.py               DXF 도면 → 배경 SVG
docs/                         각 주제별 검토 문서
```

## 빠른 시작

```bash
pip install -r requirements.txt

# 1) 작화 화면 열기 — 브라우저로 직접 열면 된다
open prototype/hmi-authoring-poc.html

# 2) 포인트 리스트에서 화면 자동 생성
python3 tools/gen_screen.py tools/sample_points.csv -o screens/

# 3) 실 데이터 연결 (모의 드라이버)
python3 tools/point_bridge.py --port 8765
#    화면: hmi-authoring-poc.html?ws=ws://localhost:8765

# 4) 심볼 라이브러리 다시 만들기
python3 tools/build_symbol_library.py prototype/symbols

# 5) 도면을 배경용 SVG 로
python3 tools/dxf_to_svg.py prototype/drawings/sample-plan.dxf
```

`file://` 로 열면 브라우저가 CORS 때문에 라이브러리 자동 로드를 막는다.
화면 안의 **[라이브러리]** 버튼으로 직접 열거나, 정적 웹서버로 띄우면 된다.

### 작화 단축키

| 키 | 동작 |
|---|---|
| 클릭 / Shift+클릭 | 선택 / 선택 추가·해제 |
| 빈 곳 드래그 | 범위 선택 |
| 방향키 / Shift+방향키 | 1px / 10px 이동 |
| Ctrl+Z · Ctrl+Y | 되돌리기 · 다시하기 (100단계) |
| Ctrl+C · Ctrl+V · Ctrl+D | 복사 · 붙여넣기 · 복제 |
| Ctrl+A · Esc · Delete | 전체 선택 · 선택 해제 · 삭제 |
| 휠 · Ctrl+0 | 확대·축소(0.2~4배) · 원래대로 |
| Space+드래그 · 가운데 버튼 드래그 | 화면 이동 |

정렬 6종과 균등 배치는 오른쪽 패널의 **[정렬 · 순서]** 버튼으로 한다.

## 검토 문서

| 문서 | 내용 |
|---|---|
| [hmi-graphics-feasibility.md](docs/hmi-graphics-feasibility.md) | 작화 시스템 3개 층, 실제 공수가 몰리는 곳, 단계별 계획 |
| [symbol-library.md](docs/symbol-library.md) | 포맷별 판정, 훅 규약, 라이브러리 분리 구조 |
| [auto-generation-with-local-ai.md](docs/auto-generation-with-local-ai.md) | 자동 생성 파이프라인, 로컬 LLM의 자리, 모델·하드웨어 |
| [device-connection.md](docs/device-connection.md) | 브리지 구조, 구독·재연결, 프로토콜별 상태 |
| [drawing-reference.md](docs/drawing-reference.md) | DXF/DWG/PDF 경로, 변환 도구 비교, 라이선스 함정 |

## 설계에서 반복되는 원칙 세 가지

이 저장소의 결정 대부분이 아래 셋에서 나왔다.

**1. 화면은 코드가 아니라 데이터다.**
노드 하나가 `type / x,y,w,h / tag / mode` 네 가지만 가지면, 자동 생성도
일괄 수정도 전부 JSON 다루는 문제로 환원된다.

**2. 정의는 한 곳에만 둔다.**
심볼은 `library.json`, 도면은 별도 SVG. 화면은 참조만 한다. 심볼 하나를
고칠 때 다시 만드는 파일이 화면 수만큼에서 1개가 된다.

**3. 틀렸을 때 조용하지 않게 한다.**
심볼이 없으면 빨간 점선 상자로 드러내고, 통신이 끊기면 값을 흐리게 한다.
**오래된 값을 현재 값처럼 보여주는 것**이 현장에서 제일 위험하다.

## 아직 안 된 것

| 항목 | 이유 |
|---|---|
| SOX 드라이버 | 골격만. 프레이밍·주소 매핑·인증을 실제 장비에서 확인해야 한다 |
| 브리지 인증 | 없음. 폐쇄망 전제. 아니라면 운영 전 필수 |
| DWG 변환 | LibreDWG(GPL-3.0) / ODA(독점) 중 법무 판단 필요 |
| PDF 도면 | 경로만 확인(PyMuPDF). 미구현 |
| 편집 UX | 되돌리기·다중선택·정렬·z-order·확대는 됨. 그룹화·정렬 가이드선·인쇄는 없음 |
| 도면 좌표 정합 | 축척 맞추기 없이 화면에 맞춰 늘려 넣을 뿐 |

## 확인되면 바로 좁혀지는 것들

- **GreenSCADA 소스** → 기존 화면 저장 포맷이 있으면 그걸 따르는 게 맞다
- **심볼 파일 하나** → SVG인지 비트맵인지로 라이브러리 경로 확정
- **도면 파일 하나** → 블록 참조·해칭 등 실무 요소 대응 확정
- **장비 정보** → SOX인지 BACnet/Modbus인지로 드라이버 확정
- **화면 규모** → 총 화면 수·화면당 포인트 수로 성능 설계 확정
