# 기존 도면 연결 검토 — DWG / DXF / PDF

작성일: 2026-12-19

## 결론

**도면을 배경으로 깔고 그 위에 심볼을 얹는 경로를 권한다.** 구현·검증 완료.

CAD 편집 기능을 직접 만들 필요가 없다. 작화에 필요한 건 도면을 *편집*하는
게 아니라 *참조*하는 것이고, 그건 SVG 변환 한 번이면 끝난다.

```
도면.dxf ──(tools/dxf_to_svg.py)──> 배경.svg ──> 작화 화면 배경 레이어
                                                        │
                                                심볼은 그 위에 별도 레이어
```

도면과 심볼은 **끝까지 섞이지 않는다.** 도면이 개정되면 배경만 갈아끼우고
심볼 배치는 그대로 둔다. 반대로 심볼을 고쳐도 도면은 건드리지 않는다.

## 포맷별 경로

| 입력 | 경로 | 상태 |
|---|---|---|
| **DXF** | `ezdxf` → SVG (레이어 보존) | **구현·검증 완료** |
| **DWG** | DWG→DXF 변환 후 위와 동일 | 변환 도구 선택 필요 — 아래 라이선스 주의 |
| **PDF (벡터)** | PyMuPDF `get_drawings()` 또는 `pdf2svg` → SVG | 경로 확인, 미구현 |
| **PDF (스캔)** | 이미지 배경으로만 사용 | 벡터 편집·레이어 제어 불가 |

스캔 PDF는 선 하나하나가 픽셀이라 레이어를 끄거나 치수를 읽을 수 없다.
배경 그림으로는 충분하지만 그 이상은 안 된다. 기대치를 여기서 맞춰야 한다.

## DXF 변환 — 두 후보를 같은 파일로 비교했다

샘플 도면(벽 6, 장비 3, 덕트 2, 텍스트 4 = 15 엔티티, 레이어 4개) 기준.

| | [ezdxf](https://ezdxf.mozman.at/) (Python, MIT) | [dxf](https://www.npmjs.com/package/dxf) (npm, MIT) |
|---|---|---|
| 렌더된 엔티티 | **15 / 15** | 9 / 15 |
| 텍스트 | **외곽선으로 렌더됨** | **통째로 누락** |
| 레이어 정보 | 파싱 결과에 있음 | SVG 출력에 없음 |
| 출력 크기 | 7.6 KB | 1.0 KB |

**ezdxf 를 쓴다.** npm `dxf` 는 도면 글자(실명, 장비 태그)를 전부 날린다.
배경 도면에서 "CH-1" 같은 글자가 사라지면 배경으로서의 가치가 크게 줄어든다.

주의: ezdxf 도 텍스트를 **글자가 아니라 외곽선(path)으로** 내보낸다.
보이지만 검색·편집은 안 된다. 배경 용도로는 문제없다.

### 기본 출력을 그대로 쓰면 안 되는 이유 세 가지

구현하면서 실제로 부딪힌 것들이다.

1. **페이지 배경 사각형** — ezdxf 는 레이어를 따로 렌더할 때마다 페이지
   배경 사각형을 같이 그린다. 겹쳐 쌓으면 도면이 아니라 사각형만 보인다.
   제거한다.
2. **CSS 클래스 이름 충돌** — 레이어마다 `.C1 .C2 ...` 를 다시 쓴다.
   `<style>` 은 문서 전역이라 마지막 레이어 정의가 모든 레이어의 선 굵기를
   덮어쓴다. 레이어별 접두사(`L0C1`)로 분리한다.
3. **선 색이 검은색/흰색으로 고정** — ezdxf 는 페이지 배경색에 맞춰 선 색을
   정한다. 작화 화면 배경색과 다르면 도면이 묻혀서 안 보인다.
   `currentColor` 로 바꿔 화면 쪽에서 색을 정하게 한다.

세 가지 모두 `tools/dxf_to_svg.py` 에서 처리한다.

## DWG — 여기가 유일한 함정이다

DWG 는 폐쇄 포맷이라 직접 읽을 수 없다. DXF 로 변환해야 하는데,
**두 선택지 모두 그냥 쓰기 어렵다.**

| 도구 | 라이선스 | 문제 |
|---|---|---|
| [LibreDWG](https://www.gnu.org/software/libredwg/) | **GPL-3.0+** | 제품에 링크하면 제품 전체가 GPL 전염 |
| [ODA File Converter](https://en.wikipedia.org/wiki/Open_Design_Alliance) | **독점(무료 배포)** | 소스 비공개, 재배포 조건 확인 필요 |

LibreDWG 의 GPLv3 는 역사적으로 FreeCAD·LibreCAD·Blender 가 쓰지 못했던
바로 그 이유다. 상용 제품에 넣을 거라면 **법무 확인이 필요하다.**

**완화책**: 변환을 제품에 링크하지 않고 **별도 실행 파일로 호출**하는 구조.
현장에서 DWG 를 받으면 변환 단계를 한 번 거쳐 DXF 로 만들고, 제품은 DXF 만
다룬다. 이러면 제품 코드가 GPL 라이브러리와 링크되지 않는다.
다만 배포 형태에 따라 판단이 달라지므로 확정 전에 확인해야 한다.

**가장 안전한 길**: 현장에 **DXF 로 내보내 달라고 요청하는 것**이다.
AutoCAD 를 포함한 모든 CAD 가 DXF 내보내기를 지원한다. 변환 도구 문제가
통째로 사라진다. 가능하면 이 길을 먼저 시도할 것을 권한다.

## 오픈소스 CAD 편집기 — 참고용

도면을 *편집*까지 해야 한다면 후보는 아래와 같다. 다만 작화 목적에는
과하다는 것이 이 검토의 결론이다.

| 프로젝트 | 성격 | 라이선스 |
|---|---|---|
| [MLightCAD](https://github.com/mlightcad/mlightcad) | 브라우저에서 도는 DXF/DWG 뷰어·편집기. AutoCAD 식 리본·커맨드라인 | DWG 읽기는 LibreDWG 연동(GPL-3.0) |
| [OpenCADStudio](https://github.com/HakanSeven12/OpenCADStudio) | Rust, 2D/3D, DWG/DXF 네이티브 읽기·쓰기 | GPL-3.0, 개발 중 |
| [LibreCAD](https://en.wikipedia.org/wiki/LibreCAD) | 성숙한 데스크톱 2D CAD | GPL-2.0 |
| [awesome-cad](https://github.com/mlightcad/awesome-cad) | 오픈소스 CAD 도구 목록 | — |

MLightCAD 는 브라우저 기반이라 우리 스택과 제일 가깝지만, **DWG 읽기가
LibreDWG(GPL-3.0)에 의존**한다는 점이 위 함정과 같다.

## Hugging Face — 도면 인식 모델·데이터셋

도면에서 심볼을 자동으로 찾아내 배치까지 시키는 경로를 조사했다.

| 자원 | 내용 | 주의 |
|---|---|---|
| [FloorPlanCAD](https://huggingface.co/datasets/Voxel51/FloorPlanCAD) | 건축 도면 15,000+ 장, 심볼 30종 어노테이션 | 라이선스 표기 불일치 (CC BY-SA 4.0 / NC) |
| [SamirShabani/Architect](https://huggingface.co/SamirShabani/Architect) | YOLOv8m 건축 심볼 탐지, mAP50-95 0.81 | **CC BY-NC 4.0 — 상업적 사용 불가** |
| [floorcad-yolov8n-detect](https://huggingface.co/mudasir13cs/floorcad-yolov8n-detect) | YOLOv8n, 심볼 35종 | 경량 |
| [rfdetr-pid-detector](https://huggingface.co/dimtri009/rfdetr-pid-detector) | P&ID 심볼 32종, RF-DETR | 설비 도면에 더 가까움 |
| [digitize-pid-symbols](https://huggingface.co/datasets/hamzas/digitize-pid-symbols) | 합성 P&ID 500장 심볼 데이터셋 | |

### 판단: ML 을 크리티컬 패스에 두지 말 것

세 가지 이유다.

1. **문제가 다르다.** 이 모델들은 도면 *이미지*에서 심볼을 찾는다. 우리는
   도면을 벡터로 이미 갖고 있고(DXF), 필요한 건 인식이 아니라 배치다.
   벡터 도면을 이미지로 만들어 인식시키는 건 정보를 버렸다가 추측으로
   되찾는 일이다.
2. **라이선스.** 가장 성능 좋은 모델이 **비상업용(CC BY-NC)** 이다.
   데이터셋 라이선스 표기도 출처마다 엇갈린다.
3. **HVAC 전용은 없다.** 건축 평면도와 P&ID 는 있지만, 공조·설비 도면
   벡터화를 다루는 공개 모델·데이터셋은 찾지 못했다. 직접 학습하려면
   라벨링부터 시작해야 한다.

**쓸 자리가 있다면** 자동 생성기(`tools/gen_screen.py`)의 태그 분류 쪽이지,
도면 인식 쪽이 아니다. 도면에서 "이 원이 CH-1 이다"를 알아내는 것보다
포인트 리스트에서 "CH1_RUN 은 냉동기 운전상태다"를 알아내는 쪽이
훨씬 신뢰할 만하고, 틀려도 손해가 작다.

## 구현한 것

### `tools/dxf_to_svg.py`

```bash
python3 tools/dxf_to_svg.py 도면.dxf --list          # 레이어 목록
python3 tools/dxf_to_svg.py 도면.dxf -o 배경.svg
python3 tools/dxf_to_svg.py 도면.dxf --layers WALL EQUIP
```

레이어별로 `<g data-layer="WALL">` 로 묶어 내보낸다. 도면틀·치수선처럼
배경으로는 방해만 되는 레이어를 화면에서 끌 수 있다.

### 작화 화면의 배경 레이어

- 좌측 패널에서 도면 SVG 열기, 투명도 조절, **레이어별 체크박스**
- 배경은 심볼 레이어 **아래**에 있고 `pointer-events: none` 이다 —
  도면을 깔아도 심볼 선택·드래그가 방해받지 않는다
- 씬에는 `background: { src, opacity, hidden }` 만 저장한다.
  도면 자체는 싣지 않는다 (심볼 라이브러리와 같은 원칙)
- 도면 SVG 도 외부 입력이므로 심볼과 **같은 살균 경로**를 통과한다

### 검증 결과

```
배경 로드   : 레이어 4개 (DUCT, EQUIP, TEXT, WALL) · path 15개
포인터 차단 : pointer-events none — 배경 위 클릭이 심볼로 전달됨 (배치 3개 성공)
레이어 토글 : TEXT 끄기 → display none, scene.background.hidden = ["TEXT"]
투명도      : 슬라이더 → bglayer opacity 0.6
씬 크기     : 622 B (도면은 씬에 실리지 않음)
JS 오류     : 0건
```

## 한계와 다음 단계

- **좌표 정합은 아직 수동이다.** 도면을 화면에 맞춰 늘려 넣을 뿐,
  "도면상 3,250mm 지점"과 화면 좌표를 맞추는 기능은 없다. 도면 축척을
  읽어 들이는 기능이 필요하면 별도 작업이다.
- **PDF 경로 미구현.** 벡터 PDF 는 PyMuPDF `get_drawings()` 로 같은 형태의
  SVG 를 만들 수 있다. 샘플 PDF 하나만 있으면 바로 붙일 수 있다.
- **DWG 변환 미결.** 위 라이선스 판단이 먼저다.
- 실제 현장 도면으로 검증하지 않았다. 샘플은 직접 생성한 것이라
  블록 참조(INSERT), 해칭, 치수 스타일 같은 실무 요소가 빠져 있다.
  **도면 하나만 받으면** 이 부분이 바로 확정된다.
