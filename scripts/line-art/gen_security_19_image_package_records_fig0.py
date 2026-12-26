#!/usr/bin/env python3
"""Line-art static SVG: image layers -> package record -> SBOM -> digest -> Pod,
drawn for one tag that moved from image A to image B.

Writes <repo>/<lang>/.gitbook/assets/<lang>-security-19-image-package-records-0.svg
"""
import os
import sys
from html import escape as esc

W, H = 680, 690
COL_W, COLS = 306, (20, 354)
Y_IMG, Y_SBOM, Y_POD = 116, 376, 536

COPY = {
    "ko": {
        "title": "이미지 레이어에서 Pod까지 이어지는 패키지 기록",
        "desc": ("태그 app:1.0은 전에 이미지 A를 가리켰고 지금은 이미지 B를 가리킨다. 이미지 A의 위쪽 레이어에는 lab-tool과 "
                 "그 패키지 기록이 있고 이미지 B에는 없다. SBOM 도구가 기록을 읽어 만든 목록은 A에는 lab-tool이 있고 B에는 없다. "
                 "Pod old와 new는 모두 app:1.0으로 적혀 있지만 old의 imageID는 A, new의 imageID는 B다. "
                 "그래서 imageID로 찾으면 old에서만 lab-tool이 나온다."),
        "tag": "태그 app:1.0", "was": "전에", "now": "지금",
        "img": "이미지", "cfg": "설정 (실행 명령, 환경 변수)", "top": ["레이어 2: lab-tool", "레이어 2: 메모 파일"],
        "rec": ["dpkg 기록에 lab-tool 추가", "dpkg 기록은 그대로"], "base": "레이어 1: 기본 OS와 dpkg 기록",
        "read": "SBOM 도구가 기록을 읽음", "sbom": "의 목록", "has": ["lab-tool 1.0-1 있음", "lab-tool 목록에 없음"],
        "match": "다이제스트가 같은 것끼리 연결",
    },
    "en": {
        "title": "The package record, from image layers to the Pod",
        "desc": ("The tag app:1.0 used to point at image A and now points at image B. The upper layer of image A holds lab-tool and "
                 "its package record; image B has neither. An SBOM tool reads the record, so the list for A includes lab-tool and the "
                 "list for B does not. Pods old and new both say app:1.0, but the imageID of old is A and the imageID of new is B. "
                 "Searching by imageID therefore finds lab-tool only in old."),
        "tag": "tag app:1.0", "was": "before", "now": "now",
        "img": "Image", "cfg": "config (command, environment)", "top": ["layer 2: lab-tool", "layer 2: a note file"],
        "rec": ["adds lab-tool to the dpkg record", "dpkg record unchanged"], "base": "layer 1: base OS and dpkg record",
        "read": "SBOM tool reads the record", "sbom": " list", "has": ["lab-tool 1.0-1 listed", "lab-tool not listed"],
        "match": "matched by equal digest",
    },
}

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#675f56;--accent:#ad3608;--wash:#efe5cf}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#a9afca;--accent:#ff8b5e;--wash:#272c52}}
  .paper{fill:var(--paper)}
  .card{fill:var(--wash);stroke:var(--ink);stroke-width:1.8;stroke-linejoin:round}
  .chip{fill:var(--paper);stroke:var(--ink);stroke-width:1.5}
  .chip.hit{stroke:var(--accent);stroke-width:2.6}
  .line{fill:none;stroke:var(--ink);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  .line.old{stroke:var(--soft);stroke-dasharray:3 7}
  .h{fill:var(--ink);font-size:16px;font-weight:700}
  .t{fill:var(--ink);font-size:14px;font-weight:600} .s{fill:var(--soft);font-size:13px}
  .hit-t{fill:var(--accent);font-weight:700}
  .m{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
</style>"""


def text(x, y, s, cls="t", anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text class="{cls}" x="{x}" y="{y}"{a}>{esc(s)}</text>'


def box(x, y, w, h, cls="card", r=8):
    return f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>'


def arrow(x, y1, y2):
    back = y2 - 7 if y2 > y1 else y2 + 7
    return f'<path class="line" d="M{x} {y1}V{y2}M{x - 6} {back}L{x} {y2}L{x + 6} {back}"/>'


def build(lang):
    k = COPY[lang]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
         f'<title id="title">{esc(k["title"])}</title><desc id="desc">{esc(k["desc"])}</desc>', STYLE,
         box(0, 0, W, H, "paper", 0)]
    # The tag, with the pointer it used to have and the one it has now.
    o += [box(260, 18, 160, 34, "chip", 6), text(340, 40, k["tag"], "t", "middle"),
          f'<path class="line old" d="M260 35H173V{Y_IMG - 8}"/>', text(163, 78, k["was"], "s", "end"),
          f'<path class="line" d="M420 35H507V{Y_IMG - 2}M501 {Y_IMG - 9}L507 {Y_IMG - 2}L513 {Y_IMG - 9}"/>',
          text(519, 78, k["now"], "t")]
    for i, (x, d) in enumerate(zip(COLS, "AB")):
        hit = i == 0
        cx = x + COL_W // 2
        # Image: config and layers, named by the digest of the manifest.
        o += [box(x, Y_IMG, COL_W, 208), text(x + 14, Y_IMG + 26, f'{k["img"]} {d}', "h"),
              text(x + COL_W - 14, Y_IMG + 26, f"sha256:{d}…", "t m" + (" hit-t" if hit else ""), "end"),
              box(x + 12, Y_IMG + 40, COL_W - 24, 34, "chip", 6), text(x + 24, Y_IMG + 62, k["cfg"], "s"),
              box(x + 12, Y_IMG + 82, COL_W - 24, 58, "chip" + (" hit" if hit else ""), 6),
              text(x + 24, Y_IMG + 105, k["top"][i], "t" + (" hit-t" if hit else "")),
              text(x + 24, Y_IMG + 127, k["rec"][i], "s"),
              box(x + 12, Y_IMG + 148, COL_W - 24, 46, "chip", 6), text(x + 24, Y_IMG + 176, k["base"], "t")]
        # SBOM made from that image.
        o += [arrow(cx, Y_IMG + 208, Y_SBOM), text(cx + 12, Y_SBOM - 20, k["read"], "s") if hit else "",
              box(x, Y_SBOM, COL_W, 84), text(x + 14, Y_SBOM + 28, f"sha256:{d}…{k['sbom']}", "h"),
              text(x + 14, Y_SBOM + 58, k["has"][i], "t" + (" hit-t" if hit else ""))]
        # Pod: the same tag in spec.image, a different digest in imageID.
        o += [arrow(cx, Y_SBOM + 84, Y_POD), arrow(cx, Y_POD, Y_SBOM + 84),
              text(cx + 12, Y_POD - 32, k["match"], "s") if hit else "",
              box(x, Y_POD, COL_W, 118), text(x + 14, Y_POD + 28, "Pod " + ("old" if hit else "new"), "h"),
              text(x + 14, Y_POD + 60, "image:   app:1.0", "t m"),
              text(x + 14, Y_POD + 90, f"imageID: app@sha256:{d}…", "t m" + (" hit-t" if hit else ""))]
    o.append("</svg>")
    return "\n".join(s for s in o if s) + "\n"


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in COPY:
        path = os.path.join(root, lang, ".gitbook", "assets", f"{lang}-security-19-image-package-records-0.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build(lang))
        print(path)
