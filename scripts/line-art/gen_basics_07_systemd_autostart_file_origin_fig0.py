#!/usr/bin/env python3
"""Line-art static SVG: the two parts of autostart (configuration file -> executable)
and what the package records say about each part.

Writes <repo>/<lang>/.gitbook/assets/<lang>-basics-07-systemd-autostart-file-origin-0.svg
"""
import os
import sys
from html import escape as esc

W, TOP, ROW, CARD_H = 720, 84, 122, 62
LEFT_X, RIGHT_X, CARD_W = 24, 416, 280
H = TOP + ROW * 5 + 34

COPY = {
    "ko": {
        "title": "자동 실행의 두 조각과 각각의 출처",
        "desc": ("왼쪽은 설정 파일, 오른쪽은 그 설정이 실행하는 파일이다. 다섯 가지 경우를 보인다. 둘 다 패키지 소속이고 그대로인 경우, "
                 "실행 파일의 내용만 바뀐 경우, 패키지 밖의 설정이 패키지의 셸을 부르는 경우, 둘 다 패키지 밖이지만 노드 이미지가 넣은 kubelet, "
                 "둘 다 패키지 밖이고 사람이 넣은 lab-clock. 마지막 두 경우는 패키지 기록의 답이 같다."),
        "left": "설정 파일", "left2": "무엇을 언제 실행하나", "right": "실행 파일", "right2": "실제로 도는 것",
        "same": "{} 패키지, 그대로", "changed": "{} 패키지, 내용이 바뀜", "none": "패키지 밖",
        "notes": ["둘 다 패키지가 넣은 그대로", "설정만 물으면 놓친다", "실행 파일만 물으면 놓친다",
                  "정상: kind 노드 이미지가 넣음", "실습에서 사람이 넣음. 바로 위와 답이 같아 기록만으로는 구분할 수 없다"],
    },
    "en": {
        "title": "The two parts of autostart and the origin of each",
        "desc": ("The configuration file is on the left and the file it runs is on the right. Five cases: both belong to a package and are "
                 "unchanged; only the executable's content changed; a configuration outside packages calls a packaged shell; the kubelet, "
                 "with both parts outside packages but put there by the node image; and lab-clock, with both parts outside packages and added "
                 "by a person. The package records give the same answer for the last two."),
        "left": "Configuration file", "left2": "what to run and when", "right": "Executable", "right2": "what actually runs",
        "same": "package {}, unchanged", "changed": "package {}, content changed", "none": "not in a package",
        "notes": ["Both exactly as the package installed them", "Missed if you ask only about the configuration",
                  "Missed if you ask only about the executable", "Normal: came with the kind node image",
                  "Added by a person in the lab. Same answer as above, so the records cannot tell them apart"],
    },
}

# (configuration name, state, package), (executable name, state, package)
ROWS = [
    (("systemd-tmpfiles-clean.service", "same", "systemd"), ("systemd-tmpfiles", "same", "systemd")),
    (("systemd-tmpfiles-clean.service", "same", "systemd"), ("systemd-tmpfiles", "changed", "systemd")),
    (("….service.d/lab.conf", "none", ""), ("/bin/sh", "same", "dash")),
    (("kubelet.service", "none", ""), ("/usr/bin/kubelet", "none", "")),
    (("lab-clock.service", "none", ""), ("/usr/local/bin/lab-clock", "none", "")),
]

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#675f56;--accent:#ad3608;--wash:#efe5cf}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#a9afca;--accent:#ff8b5e;--wash:#272c52}}
  .paper{fill:var(--paper)}
  .card{fill:var(--wash);stroke:var(--ink);stroke-width:1.8}
  .card.none{fill:var(--paper);stroke-dasharray:7 5}
  .card.changed{stroke:var(--accent);stroke-width:2.8}
  .arrow{fill:none;stroke:var(--ink);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  .h{fill:var(--ink);font-size:17px;font-weight:700}
  .t{fill:var(--ink);font-size:14px;font-weight:600} .s{fill:var(--soft);font-size:14px}
  .changed-t{fill:var(--accent);font-weight:700}
  .m{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
</style>"""


def card(x, y, part, k):
    name, state, package = part
    label = k[state].format(package)
    return (f'<rect class="card {state}" x="{x}" y="{y}" width="{CARD_W}" height="{CARD_H}" rx="8"/>'
            f'<text class="t m" x="{x + 14}" y="{y + 26}">{esc(name)}</text>'
            f'<text class="s{" changed-t" if state == "changed" else ""}" x="{x + 14}" y="{y + 48}">{esc(label)}</text>')


def build(lang):
    k = COPY[lang]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
         f'<title id="title">{esc(k["title"])}</title><desc id="desc">{esc(k["desc"])}</desc>', STYLE,
         f'<rect class="paper" width="{W}" height="{H}"/>']
    for x, head, sub in ((LEFT_X, k["left"], k["left2"]), (RIGHT_X, k["right"], k["right2"])):
        o.append(f'<text class="h" x="{x}" y="32">{esc(head)}</text><text class="s" x="{x}" y="54">{esc(sub)}</text>')
    for i, (config, program) in enumerate(ROWS):
        y = TOP + ROW * i
        mid, start, end = y + CARD_H / 2, LEFT_X + CARD_W + 12, RIGHT_X - 12
        o.append(card(LEFT_X, y, config, k))
        o.append(f'<path class="arrow" d="M{start} {mid}H{end}M{end - 9} {mid - 6}L{end} {mid}L{end - 9} {mid + 6}"/>')
        o.append(f'<text class="s m" x="{(start + end) / 2}" y="{mid - 12}" text-anchor="middle">Exec…</text>')
        o.append(card(RIGHT_X, y, program, k))
        o.append(f'<text class="s" x="{LEFT_X}" y="{y + CARD_H + 24}">{i + 1}. {esc(k["notes"][i])}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in COPY:
        path = os.path.join(root, lang, ".gitbook", "assets", f"{lang}-basics-07-systemd-autostart-file-origin-0.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build(lang))
        print(path)
