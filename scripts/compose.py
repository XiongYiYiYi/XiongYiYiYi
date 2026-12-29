"""把生成的贪吃蛇嵌进主页模板，输出最终的浅色和深色图片"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TERM_H, BAR_H = 204, 44


def compose(template: Path, snake: Path, out: Path):
    tpl = template.read_text(encoding="utf-8")
    svg = snake.read_text(encoding="utf-8").strip()
    root = re.match(r"<svg\b[^>]*>", svg)
    box = root and re.search(r'viewBox="([^"]+)"', root.group())
    if not box or not svg.endswith("</svg>"):
        sys.exit(f"无法识别的 SVG 格式: {snake}")
    vx, vy, vw, vh = map(float, box.group(1).split())
    body = svg[root.end():-len("</svg>")]

    mid = int(re.search(r'data-mid="(\d+)"', tpl).group(1))
    # 没有贡献时不会出现进度条，收起底部空白
    has_bar = 'class="u ' in body
    content_h = vh if has_bar else vh - 32
    # 让格子区域与两侧 28px 的留白对齐
    scale = 824 / (vw + 2 * vx)
    top = mid + 34
    x = 28
    y = top - vy * scale
    section_h = round(content_h * scale) + 4
    term_y = top + section_h
    bar_y = term_y + TERM_H
    H = bar_y + BAR_H

    group = f'<g class="snake-wrap" transform="translate({x:.2f} {y:.2f}) scale({scale})">{body}</g>'
    result = (tpl.replace(f' data-mid="{mid}"', "")
              .replace("__TERM_Y__", str(term_y))
              .replace("__BAR_Y__", str(bar_y))
              .replace("__MOTTO_Y__", str(bar_y + 28))
              .replace("__H1__", str(H - 1))
              .replace("__H__", str(H))
              .replace("<!--SNAKE-->", group))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result, encoding="utf-8")


if __name__ == "__main__":
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "build")
    dst = Path(sys.argv[2] if len(sys.argv) > 2 else "dist")
    compose(ROOT / "assets" / "template-light.svg", src / "github-snake.svg", dst / "profile-light.svg")
    compose(ROOT / "assets" / "template-dark.svg", src / "github-snake-dark.svg", dst / "profile-dark.svg")
