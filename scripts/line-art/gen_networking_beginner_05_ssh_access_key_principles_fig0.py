#!/usr/bin/env python3
"""Line-art static SVG: the order of one SSH connection and where the key exchange,
the host key and the user key are used.

Writes <repo>/<lang>/.gitbook/assets/<lang>-networking-beginner-05-ssh-access-key-principles-0.svg
"""
import os
import sys
from html import escape as esc

W, H = 720, 742
CARD_W, CARD_H = 208, 78
LEFT, RIGHT = 20, W - 20 - CARD_W
MID = W / 2

COPY = {
    "ko": {
        "title": "SSH 연결 순서와 키 교환, 호스트 키, 사용자 키가 쓰이는 위치",
        "desc": ("위에서 아래로 네 단계다. 1 협상: 양쪽이 버전과 알고리즘 목록을 주고받는다. "
                 "2 키 교환: 양쪽이 임시 키의 공개 값만 주고받아 같은 세션 키를 만든다. "
                 "3 서버 확인: 서버가 호스트 개인 키로 서명해 보내고 클라이언트가 known_hosts와 비교한다. "
                 "여기서부터 세션 키로 암호화된다. "
                 "4 로그인: 클라이언트가 사용자 개인 키로 서명해 보내고 서버가 authorized_keys와 비교한다."),
        "client": "클라이언트", "server": "서버",
        "steps": [
            ("ink", "1. 협상", "버전, 알고리즘 목록", "both",
             ["알고리즘 목록", "원하는 순서대로"], ["알고리즘 목록", "지원하는 것"]),
            ("bl", "2. 키 교환", "임시 키의 공개 값", "both",
             ["임시 키", "이번 연결에만 씀", "→ 세션 키 계산"], ["임시 키", "이번 연결에만 씀", "→ 같은 세션 키 계산"]),
            ("acc", "3. 서버 확인", "호스트 공개 키, 서명", "left",
             ["known_hosts", "내가 아는 그 서버인가?"], ["호스트 개인 키", "이번 키 교환에 서명"]),
            ("gr", "4. 로그인", "사용자 공개 키, 서명", "right",
             ["사용자 개인 키", "이번 연결에 서명"], ["authorized_keys", "허용한 사용자인가?"]),
        ],
        "plain": "아직 암호화되지 않음", "sealed": "여기서부터 세션 키로 암호화",
        "after": "이후의 명령과 출력도 같은 통로로 오간다",
    },
    "en": {
        "title": "Order of an SSH connection and where the key exchange, host key and user key are used",
        "desc": ("Four steps from top to bottom. 1 Negotiation: both sides exchange versions and algorithm lists. "
                 "2 Key exchange: both sides exchange only the public values of temporary keys and derive the same "
                 "session keys. 3 Server check: the server signs with its host private key and the client compares "
                 "the key with known_hosts. From here on, session keys encrypt the traffic. "
                 "4 Login: the client signs with the user private key and the server checks authorized_keys."),
        "client": "Client", "server": "Server",
        "steps": [
            ("ink", "1. Negotiation", "version, algorithm lists", "both",
             ["Algorithm list", "in order of preference"], ["Algorithm list", "what it supports"]),
            ("bl", "2. Key exchange", "temporary public values", "both",
             ["Temporary key", "this connection only", "→ derives session keys"],
             ["Temporary key", "this connection only", "→ derives the same keys"]),
            ("acc", "3. Server check", "host public key, signature", "left",
             ["known_hosts", "the server I know?"], ["Host private key", "signs this key exchange"]),
            ("gr", "4. Login", "user public key, signature", "right",
             ["User private key", "signs this connection"], ["authorized_keys", "an allowed user?"]),
        ],
        "plain": "not encrypted yet", "sealed": "encrypted with session keys from here",
        "after": "commands and output use the same channel",
    },
}

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#5f574f;--accent:#b93a0a;--blue:#1864ab;--green:#2b6e3f;--wash:#eadfc5}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#b3b9d2;--accent:#ff8b5e;--blue:#8cc8ff;--green:#8fdba6;--wash:#2b3160}}
  .paper{fill:var(--paper)} .wash{fill:var(--wash)}
  .card{fill:var(--paper);stroke:var(--ink);stroke-width:2;stroke-linejoin:round}
  .card.bl{stroke:var(--blue)} .card.acc{stroke:var(--accent)} .card.gr{stroke:var(--green)}
  .line{fill:none;stroke:var(--ink);stroke-width:2.2;stroke-linecap:round}
  .line.bl{stroke:var(--blue)} .line.acc{stroke:var(--accent)} .line.gr{stroke:var(--green)}
  .head{fill:var(--ink)} .head.bl{fill:var(--blue)} .head.acc{fill:var(--accent)} .head.gr{fill:var(--green)}
  .rule{stroke:var(--soft);stroke-width:1.5;stroke-dasharray:3 6}
  .h{fill:var(--ink);font-size:19px;font-weight:700}
  .t{fill:var(--ink);font-size:16px;font-weight:600} .s{fill:var(--soft);font-size:14px}
</style>"""


def text(x, y, cls, value, anchor="start"):
    return f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{esc(value)}</text>'


def card(x, y, cls, lines):
    o = [f'<rect class="card {cls}" x="{x}" y="{y}" width="{CARD_W}" height="{CARD_H}" rx="7"/>']
    first = y + (24 if len(lines) == 3 else 33)
    for i, line in enumerate(lines):
        o.append(text(x + 14, first + i * 21, "s" if i else "t", line))
    return "".join(o)


def arrow(y, cls, way):
    x1, x2 = LEFT + CARD_W + 10, RIGHT - 10
    o = [f'<path class="line {cls}" d="M{x1 + 6} {y} H{x2 - 6}"/>']
    if way in ("both", "right"):
        o.append(f'<path class="head {cls}" d="M{x2} {y} l-12 -6 l0 12 z"/>')
    if way in ("both", "left"):
        o.append(f'<path class="head {cls}" d="M{x1} {y} l12 -6 l0 12 z"/>')
    return "".join(o)


def build(lang):
    k = COPY[lang]
    tops = [76, 218, 360, 566]
    seal = 482
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
         f'<title id="title">{esc(k["title"])}</title><desc id="desc">{esc(k["desc"])}</desc>', STYLE,
         f'<rect class="paper" width="{W}" height="{H}"/>',
         f'<rect class="wash" y="{seal}" width="{W}" height="{H - seal}"/>',
         f'<line class="rule" x1="0" x2="{W}" y1="{seal}" y2="{seal}"/>',
         text(LEFT + CARD_W / 2, 34, "h", k["client"], "middle"),
         text(RIGHT + CARD_W / 2, 34, "h", k["server"], "middle"),
         text(MID, 34, "s", k["plain"], "middle"),
         text(MID, seal + 30, "t", k["sealed"], "middle")]
    for top, (cls, name, sent, way, left, right) in zip(tops, k["steps"]):
        o += [text(MID, top + 4, "t", name, "middle"),
              card(LEFT, top + 14, cls, left), card(RIGHT, top + 14, cls, right),
              arrow(top + 46, cls, way), text(MID, top + 72, "s", sent, "middle")]
    o += [arrow(686, "ink", "both"), text(MID, 714, "s", k["after"], "middle"), "</svg>"]
    return "\n".join(o) + "\n"


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in COPY:
        path = os.path.join(root, lang, ".gitbook", "assets",
                            f"{lang}-networking-beginner-05-ssh-access-key-principles-0.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(build(lang))
        print(path)
