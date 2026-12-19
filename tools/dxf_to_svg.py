#!/usr/bin/env python3
"""DXF 도면 → 작화 배경용 SVG.

왜 필요한가
-----------
기존 도면 위에 심볼을 얹으려면 도면이 먼저 화면에 떠야 한다.
브라우저는 DXF 를 못 읽으므로 SVG 로 바꿔서 배경 레이어로 깐다.

    도면.dxf ──(이 스크립트)──> 배경.svg ──> 작화 화면의 배경 레이어
                                                      │
                                              그 위에 심볼 배치

레이어를 살려서 내보낸다
-----------------------
도면에는 치수선·해칭·도면틀처럼 배경으로는 방해만 되는 레이어가 많다.
레이어별로 <g data-layer="WALL"> 로 묶어 두면 화면에서 켜고 끌 수 있다.
ezdxf 기본 출력은 레이어 구분이 없어서, 레이어마다 따로 렌더해 합친다.

알아둘 것
---------
- **텍스트는 글자가 아니라 외곽선(path)으로 나간다.** 보이기는 하지만
  검색·편집은 안 된다. 배경으로 쓰는 데는 문제없다.
- DWG 는 이 스크립트로 못 읽는다. 먼저 DXF 로 변환해야 한다
  (docs/drawing-reference.md 의 라이선스 주의사항 참조).

사용법
------
    python3 tools/dxf_to_svg.py 도면.dxf -o 배경.svg
    python3 tools/dxf_to_svg.py 도면.dxf --layers WALL EQUIP   # 일부만
    python3 tools/dxf_to_svg.py 도면.dxf --list                # 레이어 목록만
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

try:
    import ezdxf
    from ezdxf.addons.drawing import RenderContext, Frontend, layout, svg
    from ezdxf.addons.drawing.config import Configuration
except ImportError:
    print("ezdxf 가 필요합니다:  pip install ezdxf", file=sys.stderr)
    raise SystemExit(1)

RE_VIEWBOX = re.compile(r'viewBox="([^"]+)"')
RE_BODY = re.compile(r"<svg[^>]*>(.*)</svg>", re.S)
# ezdxf 출력의 바깥 <g ...> 한 겹 — 레이어 그룹으로 갈아끼우기 위해 벗긴다
RE_OUTER_G = re.compile(r"^\s*<g\b[^>]*>(.*)</g>\s*$", re.S)
RE_COLOR = re.compile(r'(fill|stroke)="(#[0-9a-fA-F]{3,8}|rgb\([^)]*\))"')
RE_CSS_COLOR = re.compile(r"\b(fill|stroke)\s*:\s*(#[0-9a-fA-F]{3,8}|rgb\([^)]*\))")
# ezdxf 는 레이어를 따로 렌더할 때마다 페이지 배경 사각형을 함께 그린다.
# 겹쳐 쌓으면 도면이 아니라 사각형만 보인다.
RE_PAGE_RECT = re.compile(r'<rect\b[^>]*\bwidth="\d+"[^>]*/>', re.I)
RE_CLASS_DEF = re.compile(r"\.(C\d+)\b")
RE_CLASS_USE = re.compile(r'class="([^"]*)"')


def strip_page_rect(svg_text: str) -> str:
    return RE_PAGE_RECT.sub("", svg_text, count=1)


def monochrome(svg_text: str) -> str:
    """색을 currentColor 로 바꾼다 (속성과 <style> 양쪽).

    ezdxf 는 페이지 배경색에 맞춰 선 색을 정한다. 작화 화면의 배경색은
    그와 다르므로, 색을 화면 쪽에서 정하게 넘긴다.
    """
    svg_text = RE_COLOR.sub(lambda m: f'{m.group(1)}="currentColor"', svg_text)
    return RE_CSS_COLOR.sub(lambda m: f"{m.group(1)}: currentColor", svg_text)


def namespace_classes(svg_text: str, prefix: str) -> str:
    """레이어마다 .C1 .C2 ... 를 다시 쓰므로 이름이 충돌한다.

    <style> 은 문서 전역이라, 그대로 두면 마지막 레이어의 정의가 모든
    레이어의 선 굵기를 덮어쓴다. 레이어별로 접두사를 붙여 분리한다.
    """
    svg_text = RE_CLASS_DEF.sub(lambda m: f".{prefix}{m.group(1)}", svg_text)
    return RE_CLASS_USE.sub(
        lambda m: 'class="' + " ".join(
            prefix + c if RE_CLASS_DEF.fullmatch("." + c) else c
            for c in m.group(1).split()) + '"',
        svg_text)


def render(msp, ctx, entities=None) -> tuple[str, str]:
    """엔티티 묶음을 SVG 문자열로. (viewBox, 내용) 반환."""
    backend = svg.SVGBackend()
    frontend = Frontend(ctx, backend, config=Configuration())
    if entities is None:
        frontend.draw_layout(msp)
    else:
        frontend.draw_entities(entities)
    out = backend.get_string(layout.Page(0, 0, layout.Units.mm))
    vb = RE_VIEWBOX.search(out)
    body = RE_BODY.search(out)
    return (vb.group(1) if vb else ""), (body.group(1) if body else "")


def convert(path: Path, only: list[str] | None, mono: bool = True
            ) -> tuple[str, list[str], int]:
    doc = ezdxf.readfile(str(path))
    msp = doc.modelspace()
    ctx = RenderContext(doc)

    layers: dict[str, list] = {}
    for e in msp:
        layers.setdefault(e.dxf.layer, []).append(e)
    names = sorted(layers)
    if only:
        missing = [n for n in only if n not in layers]
        if missing:
            print(f"  경고: 도면에 없는 레이어 — {', '.join(missing)}", file=sys.stderr)
        names = [n for n in names if n in only]
    if not names:
        raise SystemExit("내보낼 레이어가 없습니다")

    # 전체를 한 번 렌더해 공통 viewBox 를 얻는다. 레이어마다 따로 구하면
    # 범위가 제각각이라 겹쳐 놓았을 때 어긋난다.
    viewbox, _ = render(msp, ctx)

    parts, drawn = [], 0
    for name in names:
        _, body = render(msp, ctx, layers[name])
        inner = RE_OUTER_G.match(body.strip())
        content = inner.group(1) if inner else body
        if not content.strip():
            continue
        drawn += len(layers[name])
        content = strip_page_rect(content)
        if mono:
            content = monochrome(content)
        content = namespace_classes(content, f"L{len(parts)}")
        if not content.strip():
            continue
        parts.append(f'  <g data-layer="{name}">{content}\n  </g>')

    out = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="{viewbox}" preserveAspectRatio="xMinYMin meet">\n'
        f'  <!-- {path.name} · 레이어 {len(parts)}개 · 텍스트는 외곽선으로 변환됨 -->\n'
        + "\n".join(parts)
        + "\n</svg>\n"
    )
    return out, names, drawn


def main(argv=None):
    ap = argparse.ArgumentParser(description="DXF 도면 → 배경용 SVG")
    ap.add_argument("dxf", type=Path)
    ap.add_argument("-o", "--out", type=Path, help="출력 SVG (기본: 같은 이름 .svg)")
    ap.add_argument("--layers", nargs="*", help="내보낼 레이어 (기본: 전부)")
    ap.add_argument("--list", action="store_true", help="레이어 목록만 출력")
    ap.add_argument("--keep-colors", action="store_true",
                    help="도면 원색 유지 (기본: currentColor 로 바꿔 화면이 색을 정하게 함)")
    args = ap.parse_args(argv)

    if not args.dxf.exists():
        print(f"파일이 없습니다: {args.dxf}", file=sys.stderr)
        return 1

    if args.list:
        doc = ezdxf.readfile(str(args.dxf))
        counts: dict[str, int] = {}
        for e in doc.modelspace():
            counts[e.dxf.layer] = counts.get(e.dxf.layer, 0) + 1
        for name in sorted(counts):
            print(f"  {name:<16} {counts[name]:>5} 개")
        return 0

    out_svg, names, drawn = convert(args.dxf, args.layers, mono=not args.keep_colors)
    out = args.out or args.dxf.with_suffix(".svg")
    out.write_text(out_svg, encoding="utf-8")
    print(f"{out}  {len(out_svg) / 1024:.1f} KB")
    print(f"  레이어 {len(names)}개: {', '.join(names)}")
    print(f"  엔티티 {drawn}개 · 텍스트는 외곽선(path)으로 변환됨")
    if not args.keep_colors:
        print("  색상은 currentColor — 화면 쪽에서 정합니다 (--keep-colors 로 원색 유지)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
