#!/usr/bin/env python3
"""SVG 폴더 → 심볼 라이브러리 파일(library.json).

왜 분리하는가
-------------
심볼 정의를 화면 JSON 안에 넣으면, 화면이 수십 장일 때 같은 심볼이 수십 번
복제된다. 심볼 하나를 고치면 모든 화면 파일을 다시 써야 한다.
라이브러리를 한 곳에 두고 화면은 id 로만 참조하면 그 문제가 사라진다.

    prototype/symbols/*.svg   ← 디자이너가 그려서 넣는 곳
            │  (이 스크립트)
            ▼
    prototype/symbols/library.json   ← 화면이 참조하는 라이브러리
            ▲
            │  type: "lib:보일러"
    screens/*.json                   ← 심볼 정의를 싣지 않는다

살균(sanitize)은 여기서 하지 않는다
----------------------------------
스크립트·이벤트 핸들러 제거는 **화면을 그리는 브라우저 쪽에서** 한다.
살균 로직을 두 곳에 두면 한쪽만 고쳐지는 날이 오고, 그때 뚫린다.
이 스크립트는 포장만 하고, 위험 요소가 보이면 경고만 띄운다.

사용법
------
    python3 tools/build_symbol_library.py prototype/symbols
    python3 tools/build_symbol_library.py prototype/symbols -o /tmp/lib.json --name "현장 심볼"
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

# 브라우저 쪽 parseSymbol 과 같은 훅 이름
HOOKS = ("level", "rotor", "lamp", "readout")

RE_VIEWBOX = re.compile(r'\bviewBox\s*=\s*["\']([^"\']+)["\']', re.I)
RE_SIZE = re.compile(r'\b(width|height)\s*=\s*["\']([\d.]+)\w*["\']', re.I)
RE_HOOK = re.compile(r'\b(?:data-part|id)\s*=\s*["\']\s*(?:part-)?(' +
                     "|".join(HOOKS) + r')\s*["\']', re.I)
RE_RISK = re.compile(r'<\s*script\b|<\s*foreignObject\b|\son\w+\s*=|javascript:', re.I)


def measure(svg: str) -> tuple[int, int, str]:
    """viewBox 우선, 없으면 width/height, 그것도 없으면 기본값 100x100."""
    m = RE_VIEWBOX.search(svg)
    if m:
        parts = m.group(1).replace(",", " ").split()
        if len(parts) == 4:
            try:
                vb = [float(x) for x in parts]
                return round(vb[2]), round(vb[3]), " ".join(str(x) for x in vb)
            except ValueError:
                pass
    size = {k.lower(): float(v) for k, v in RE_SIZE.findall(svg)}
    w = round(size.get("width", 100))
    h = round(size.get("height", 100))
    return w, h, f"0 0 {w} {h}"


def build(src: Path, name: str) -> dict:
    symbols, risky = {}, []
    for f in sorted(src.glob("*.svg")):
        svg = f.read_text(encoding="utf-8")
        sym_id = f.stem
        w, h, viewbox = measure(svg)
        hooks = sorted({h_.lower() for h_ in RE_HOOK.findall(svg)})
        if RE_RISK.search(svg):
            risky.append(sym_id)
        symbols[sym_id] = {
            "label": sym_id,
            "w": w, "h": h, "viewBox": viewbox,
            "hooks": hooks,          # 참고용. 브라우저가 로드 시 다시 계산한다.
            "svg": svg,
        }
    return {
        "format": "hmi-symbol-library",
        "version": 1,
        "name": name,
        "generated": dt.date.today().isoformat(),
        "symbols": symbols,
    }, risky


def main(argv=None):
    ap = argparse.ArgumentParser(description="SVG 폴더 → 심볼 라이브러리 파일")
    ap.add_argument("src", type=Path, help="SVG 파일이 들어 있는 폴더")
    ap.add_argument("-o", "--out", type=Path,
                    help="출력 파일 (기본: <src>/library.json)")
    ap.add_argument("--name", default="심볼 라이브러리", help="라이브러리 이름")
    args = ap.parse_args(argv)

    if not args.src.is_dir():
        print(f"폴더가 없습니다: {args.src}", file=sys.stderr)
        return 1

    lib, risky = build(args.src, args.name)
    if not lib["symbols"]:
        print(f"SVG 파일이 없습니다: {args.src}", file=sys.stderr)
        return 1

    out = args.out or (args.src / "library.json")
    out.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{out}  심볼 {len(lib['symbols'])}개  {out.stat().st_size / 1024:.1f} KB")
    for sid, s in lib["symbols"].items():
        print(f"  {sid:<10} {s['w']:>4}x{s['h']:<4} "
              f"훅: {', '.join(s['hooks']) if s['hooks'] else '없음(정적)'}")
    if risky:
        print(f"\n  주의: 스크립트/이벤트 속성이 들어 있는 심볼 — {', '.join(risky)}")
        print("  화면에 로드될 때 제거되지만, 의도한 것인지 확인하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
