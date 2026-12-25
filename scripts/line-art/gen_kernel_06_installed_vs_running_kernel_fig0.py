#!/usr/bin/env python3
"""Line-art static SVG: what a package update, a reboot and a live patch each change
on disk and in memory.

Writes <repo>/<lang>/.gitbook/assets/<lang>-kernel-06-installed-vs-running-kernel-0.svg
"""
import os
import sys
from html import escape as esc

W, TOP, ROW = 680, 58, 128
H = TOP + ROW * 4 + 44
DISK_X, MEM_X, CARD_W, CARD_H = 158, 424, 232, 100

COPY = {
    "ko": {
        "title": "업데이트, 재부팅, 라이브 패치가 디스크와 메모리에서 바꾸는 것",
        "desc": ("업데이트 전에는 디스크와 메모리에 모두 커널 A가 있다. 업데이트 뒤에는 디스크에 커널 B가 추가되고 "
                 "다음 부팅이 B로 바뀌지만 메모리는 그대로다. 재부팅 뒤에는 메모리가 커널 B와 새 boot_id로 바뀐다. "
                 "업데이트 전 상태에서 라이브 패치를 하면 커널 A의 함수 하나만 바뀌고 uname -r과 boot_id는 그대로다."),
        "disk": "디스크 (설치된 것)", "mem": "메모리 (실행 중인 것)",
        "rows": [["업데이트 전"], ["업데이트 뒤"], ["재부팅 뒤"], ["라이브 패치", "(업데이트 전", "상태에서)"]],
        "k": "커널", "next": "다음 부팅", "newfn": "새 함수 f", "module": "패치 모듈",
        "legend": "이 단계에서 바뀐 것",
    },
    "en": {
        "title": "What an update, a reboot and a live patch change on disk and in memory",
        "desc": ("Before the update, kernel A is both on disk and in memory. After the update, kernel B is added on disk "
                 "and the next boot points at B, but memory is unchanged. After the reboot, memory holds kernel B and a new "
                 "boot_id. A live patch applied to the state before the update changes one function of kernel A and leaves "
                 "uname -r and boot_id as they were."),
        "disk": "Disk (installed)", "mem": "Memory (running)",
        "rows": [["Before update"], ["After update"], ["After reboot"], ["Live patch", "(from the state", "before update)"]],
        "k": "kernel", "next": "next boot", "newfn": "new function f", "module": "patch module",
        "legend": "changed in this step",
    },
}

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#675f56;--accent:#c2410c;--wash:#efe5cf}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#a9afca;--accent:#ff8b5e;--wash:#272c52}}
  .paper{fill:var(--paper)}
  .card{fill:var(--wash);stroke:var(--ink);stroke-width:1.8;stroke-linejoin:round}
  .chip{fill:var(--paper);stroke:var(--ink);stroke-width:1.5}
  .chip.new{stroke:var(--accent);stroke-width:2.6}
  .rule{stroke:var(--soft);stroke-width:1;stroke-dasharray:2 6}
  .h{fill:var(--ink);font-size:16px;font-weight:700}
  .t{fill:var(--ink);font-size:14px;font-weight:600} .s{fill:var(--soft);font-size:13px}
  .new-t{fill:var(--accent);font-weight:700}
  .m{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
</style>"""


def chip(x, y, w, text, new=False):
    return (f'<rect class="chip{" new" if new else ""}" x="{x}" y="{y}" width="{w}" height="30" rx="6"/>'
            f'<text class="t{" new-t" if new else ""}" x="{x + w / 2}" y="{y + 20}" text-anchor="middle">{esc(text)}</text>')


def note(x, y, text, new=False):
    return f'<text class="s m{" new-t" if new else ""}" x="{x}" y="{y}">{esc(text)}</text>'


def build(lang):
    k = COPY[lang]
    a, b = f'{k["k"]} A', f'{k["k"]} B'
    # (disk chips, disk note, memory chips, uname, boot_id); each item is (text, changed)
    rows = [
        ([(a, 0)], ("A", 0), [(a, 0)], ("A", 0), ("1", 0)),
        ([(a, 0), (b, 1)], ("B", 1), [(a, 0)], ("A", 0), ("1", 0)),
        ([(a, 0), (b, 0)], ("B", 0), [(b, 1)], ("B", 1), ("2", 1)),
        ([(a, 0), (k["module"], 1)], ("A", 0), [(a, 0), (k["newfn"], 1)], ("A", 0), ("1", 0)),
    ]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
         f'<title id="title">{esc(k["title"])}</title><desc id="desc">{esc(k["desc"])}</desc>', STYLE,
         f'<rect class="paper" width="{W}" height="{H}"/>',
         f'<text class="h" x="{DISK_X}" y="36">{esc(k["disk"])}</text>',
         f'<text class="h" x="{MEM_X}" y="36">{esc(k["mem"])}</text>']
    for i, (disk, nxt, mem, uname, boot) in enumerate(rows):
        y = TOP + ROW * i
        if i:
            o.append(f'<line class="rule" x1="20" x2="{W - 20}" y1="{y - 14}" y2="{y - 14}"/>')
        for j, line in enumerate(k["rows"][i]):
            o.append(f'<text class="{"s" if j else "h"}" x="20" y="{y + 26 + j * 20}">{esc(line)}</text>')
        for x, chips in ((DISK_X, disk), (MEM_X, mem)):
            o.append(f'<rect class="card" x="{x}" y="{y}" width="{CARD_W}" height="{CARD_H}" rx="8"/>')
            cx = x + 12
            for text, new in chips:
                w = 116 if len(text) > 8 or text in (k["module"], k["newfn"]) else 82
                o.append(chip(cx, y + 12, w, text, new))
                cx += w + 10
        o.append(note(DISK_X + 14, y + 66, f'{k["next"]}: {nxt[0]}', nxt[1]))
        o.append(note(MEM_X + 14, y + 66, f"uname -r: {uname[0]}", uname[1]))
        o.append(note(MEM_X + 14, y + 86, f"boot_id:  {boot[0]}", boot[1]))
    y = H - 34
    o.append(f'<rect class="chip new" x="{DISK_X}" y="{y}" width="30" height="18" rx="5"/>'
             f'<text class="s" x="{DISK_X + 40}" y="{y + 14}">{esc(k["legend"])}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in COPY:
        path = os.path.join(root, lang, ".gitbook", "assets", f"{lang}-kernel-06-installed-vs-running-kernel-0.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build(lang))
        print(path)
