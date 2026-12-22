#!/usr/bin/env python3
"""Line-art static SVG: what a path, a held fd and a subPath mount point at before
and after kubelet swaps the ..data symlink of a ConfigMap volume.

Writes <repo>/<lang>/.gitbook/assets/<lang>-kernel-05-configmap-volume-file-reference-0.svg
"""
import os
import sys
from html import escape as esc

W, PANEL_H = 680, 300
H = PANEL_H * 2 + 62

COPY = {
    "ko": {
        "title": "ConfigMap 볼륨 교체 전후에 경로, fd, subPath 마운트가 가리키는 파일",
        "desc": ("교체 전에는 경로, 열어 둔 fd 3, subPath 마운트가 모두 옛 디렉터리의 inode A(INFO)를 가리킨다. "
                 "교체 후에는 ..data를 거치는 경로만 새 디렉터리의 inode B(DEBUG)에 닿고, "
                 "fd 3과 subPath 마운트는 링크 수가 0이 된 inode A(INFO)를 그대로 가리킨다."),
        "before": "교체 전", "after": "교체 후",
        "path": ["경로", "/config/log_level"],
        "fd": ["열어 둔 fd 3", "open할 때 찾은 파일"],
        "sub": ["subPath 마운트", "시작할 때 찾은 파일"],
        "old": "옛 디렉터리", "new": "새 디렉터리", "gone": "이름이 지워진 파일",
        "links": "링크 수", "link": "링크",
        "legend": [("bl", "쓸 때마다 다시 따라가는 참조"), ("acc", "한 번 찾은 파일에 고정된 참조")],
    },
    "en": {
        "title": "What a path, an fd and a subPath mount point at before and after a ConfigMap volume swap",
        "desc": ("Before the swap, the path, the held fd 3 and the subPath mount all point at inode A (INFO) in the old "
                 "directory. After the swap, only the path, which goes through ..data, reaches inode B (DEBUG) in the new "
                 "directory. fd 3 and the subPath mount still point at inode A (INFO), whose link count is now 0."),
        "before": "Before the swap", "after": "After the swap",
        "path": ["Path", "/config/log_level"],
        "fd": ["Held fd 3", "file found at open"],
        "sub": ["subPath mount", "file found at start"],
        "old": "old directory", "new": "new directory", "gone": "file with no name left",
        "links": "links", "link": "symlink",
        "legend": [("bl", "followed again on every use"), ("acc", "pinned to the file found once")],
    },
}

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#675f56;--accent:#c2410c;--blue:#1864ab;--wash:#efe5cf}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#a9afca;--accent:#ff8b5e;--blue:#8cc8ff;--wash:#272c52}}
  .paper{fill:var(--paper)}
  .box{fill:var(--paper);stroke:var(--ink);stroke-width:1.8;stroke-linejoin:round}
  .card{fill:var(--wash);stroke:var(--ink);stroke-width:2;stroke-linejoin:round}
  .gone{stroke-dasharray:6 5;stroke:var(--accent)}
  .rule{stroke:var(--soft);stroke-width:1;stroke-dasharray:2 6}
  .line{fill:none;stroke-width:2.2;stroke-linecap:round}
  .line.bl{stroke:var(--blue);stroke-dasharray:9 6} .line.acc{stroke:var(--accent)}
  .head.bl{fill:var(--blue)} .head.acc{fill:var(--accent)}
  .h{fill:var(--ink);font-size:18px;font-weight:700}
  .t{fill:var(--ink);font-size:15px;font-weight:600} .s{fill:var(--soft);font-size:13px}
  .v{fill:var(--ink);font-size:20px;font-weight:700}
  .m{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
</style>"""


def box(x, y, w, h, lines, mono=False):
    second = "s m" if mono else "s"
    return (f'<rect class="box" x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/>'
            f'<text class="t" x="{x + 12}" y="{y + 22}">{esc(lines[0])}</text>'
            f'<text class="{second}" x="{x + 12}" y="{y + 41}">{esc(lines[1])}</text>')


def card(x, y, k, where, inode, value, links, gone=False):
    return (f'<rect class="card{" gone" if gone else ""}" x="{x}" y="{y}" width="204" height="92" rx="7"/>'
            f'<text class="s" x="{x + 14}" y="{y + 22}">{esc(where)}</text>'
            f'<text class="v m" x="{x + 14}" y="{y + 50}">{value}</text>'
            f'<text class="s" x="{x + 14}" y="{y + 76}">inode {inode} · {esc(k["links"])} {links}</text>')


def arrow(x1, y1, x2, y2, cls):
    mid = (x1 + x2) / 2
    return (f'<path class="line {cls}" d="M{x1} {y1} C{mid} {y1} {mid} {y2} {x2 - 9} {y2}"/>'
            f'<path class="head {cls}" d="M{x2} {y2} l-11 -6 l0 12 z"/>')


def panel(k, top, after):
    o = [f'<text class="h" x="24" y="{top + 32}">{esc(k["after" if after else "before"])}</text>']
    ys = [top + 52, top + 136, top + 216]
    mids = [y + 26 for y in ys]
    file_x = 452
    if after:
        o.append(card(file_x, top + 38, k, k["new"], "B", "DEBUG", 1))
        o.append(card(file_x, top + 176, k, k["gone"], "A", "INFO", 0, gone=True))
        path_to, fd_to, sub_to = top + 78, top + 208, top + 238
    else:
        o.append(card(file_x, top + 116, k, k["old"], "A", "INFO", 1))
        path_to, fd_to, sub_to = top + 138, top + 162, top + 186
    o.append(arrow(204, mids[0], 260, mids[0], "bl"))
    o.append(arrow(356, mids[0], file_x, path_to, "bl"))
    o.append(arrow(204, mids[1], file_x, fd_to, "acc"))
    o.append(arrow(204, mids[2], file_x, sub_to, "acc"))
    o.append(box(24, ys[0], 180, 52, k["path"], mono=True))
    o.append(box(24, ys[1], 180, 52, k["fd"]))
    o.append(box(24, ys[2], 180, 52, k["sub"]))
    o.append(f'<rect class="box" x="260" y="{ys[0]}" width="96" height="52" rx="7"/>'
             f'<text class="t m" x="308" y="{ys[0] + 22}" text-anchor="middle">..data</text>'
             f'<text class="s" x="308" y="{ys[0] + 41}" text-anchor="middle">{esc(k["link"])}</text>')
    return "\n".join(o)


def build(lang):
    k = COPY[lang]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
         f'<title id="title">{esc(k["title"])}</title><desc id="desc">{esc(k["desc"])}</desc>', STYLE,
         f'<rect class="paper" width="{W}" height="{H}"/>',
         panel(k, 0, False),
         f'<line class="rule" x1="24" x2="{W - 24}" y1="{PANEL_H - 6}" y2="{PANEL_H - 6}"/>',
         panel(k, PANEL_H, True)]
    y = PANEL_H * 2 + 28
    for x, (cls, text) in zip((24, 344), k["legend"]):
        o.append(arrow(x, y, x + 40, y, cls) + f'<text class="s" x="{x + 50}" y="{y + 5}">{esc(text)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in COPY:
        path = os.path.join(root, lang, ".gitbook", "assets", f"{lang}-kernel-05-configmap-volume-file-reference-0.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build(lang))
        print(path)
