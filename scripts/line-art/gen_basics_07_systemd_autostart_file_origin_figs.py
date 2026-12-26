#!/usr/bin/env python3
"""Line-art static SVGs for the systemd autostart and file origin document.

  0  the two parts of autostart and what the package records say about each part
  1  from PID 1 to the program: only the unit with an enabling link is reached at boot
  2  the order of unit directories: overriding a unit and extending it with a drop-in
  3  when each kind of autostart runs: boot, login, logout and scheduled times

The canvas is 420 units wide so that the text stays readable on a phone.
Writes <repo>/<lang>/.gitbook/assets/<lang>-basics-07-systemd-autostart-file-origin-<n>.svg
"""
import os
import sys
from html import escape as esc

W, PAD = 420, 16
INNER = W - 2 * PAD

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#675f56;--accent:#ad3608;--wash:#efe5cf}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#a9afca;--accent:#ff8b5e;--wash:#272c52}}
  .paper{fill:var(--paper)}
  .card{fill:var(--wash);stroke:var(--ink);stroke-width:1.8}
  .card.none{fill:var(--paper);stroke-dasharray:7 5}
  .card.hot{stroke:var(--accent);stroke-width:2.8}
  .line{fill:none;stroke:var(--ink);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
  .line.none{stroke-dasharray:3 6} .line.hot{stroke:var(--accent);stroke-width:2.6}
  .guide{stroke:var(--soft);stroke-width:1.2;stroke-dasharray:3 5}
  .bar{fill:var(--accent)}
  .h{fill:var(--ink);font-size:16px;font-weight:700}
  .t{fill:var(--ink);font-size:15px;font-weight:600} .s{fill:var(--soft);font-size:15px}
  .hot-t{fill:var(--accent);font-weight:700}
  .m{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14.8px}
</style>"""

COPY = {
    "ko": {
        "origin": {
            "title": "자동 실행의 두 조각과 각각의 출처",
            "desc": ("위 상자는 설정 파일, 아래 상자는 그 설정이 실행하는 파일이다. 다섯 가지 경우를 보인다. 둘 다 패키지 소속이고 그대로인 경우, "
                     "실행 파일의 내용만 바뀐 경우, 패키지 밖의 설정이 패키지의 셸을 부르는 경우, 둘 다 패키지 밖이지만 노드 이미지가 넣은 kubelet, "
                     "둘 다 패키지 밖이고 사람이 넣은 lab-clock. 마지막 두 경우는 패키지 기록의 답이 같다."),
            "same": "{} 패키지, 그대로", "changed": "{} 패키지, 내용이 바뀜", "none": "패키지 밖",
            "config": "설정", "program": "실행",
            "notes": ["둘 다 패키지가 넣은 그대로", "설정만 물으면 놓친다", "실행 파일만 물으면 놓친다",
                      "정상: kind 노드 이미지가 넣음", "실습에서 넣음. 4번과 답이 같다"],
        },
        "chain": {
            "title": "부팅에서 실행 파일까지 이어지는 길",
            "desc": ("위에서 아래로 이어진다. PID 1인 systemd가 부팅 목표의 별칭인 default.target을 켠다. multi-user.target은 직접 또는 graphical.target을 거쳐 켜진다. "
                     "multi-user.target.wants 폴더에는 lab-clock.service의 링크만 있다. 링크가 가리키는 유닛 파일을 읽고 ExecStart에 적힌 "
                     "/usr/local/bin/lab-clock을 실행한다. lab-manual.service는 유닛 파일이 있어도 링크가 없어 부팅할 때 닿지 않는다."),
            "pid1": "커널이 처음 실행하는 프로그램", "default": "부팅 목표를 가리키는 별칭", "multi": "직접 또는 graphical.target을 거쳐",
            "wants": "enable이 링크를 만드는 폴더", "link": "링크 있음", "nolink": "링크 없음",
            "unit": "유닛 파일", "exec": "실제로 도는 프로그램", "start": "ExecStart=", "never": ["부르는 쪽이", "없어 실행 안 됨"],
        },
        "order": {
            "title": "유닛 폴더의 우선순위: 가리기와 덧붙이기",
            "desc": ("위는 가리기다. systemd-tmpfiles-clean.timer를 우선순위가 높은 폴더부터 찾아 /etc의 파일을 읽고, 이름이 같은 /usr/lib의 원본은 "
                     "읽지 않는다. 아래는 덧붙이기다. systemd-tmpfiles-clean.service는 /usr/lib의 원본을 먼저 읽고 /etc의 drop-in인 lab.conf를 "
                     "이어서 읽어, 원본의 ExecStart와 drop-in의 ExecStartPost를 모두 실행한다."),
            "a": "같은 이름으로 가리기: 하나만 읽는다", "b": "조각 덧붙이기: 원본 뒤에 이어 읽는다",
            "find": "찾는 순서", "read": "이것만 읽음", "empty": "같은 이름 없음", "hidden": "원본이 있지만 읽지 않음",
            "first": "1. 원본", "second": "2. drop-in", "merged": "합친 결과: 둘 다 실행",
        },
        "time": {
            "title": "부팅, 로그인, 정해진 시각 중 언제 실행되나",
            "desc": ("왼쪽에서 오른쪽으로 부팅, 로그인, 로그아웃 순서의 시간 줄 네 개다. enable한 시스템 서비스는 부팅부터 계속 돈다. "
                     "타이머가 부르는 서비스와 cron 작업은 정해진 시각마다 실행된다. linger를 끈 사용자의 유닛은 로그인부터 로그아웃까지만 돈다. "
                     "linger를 켠 사용자의 유닛은 부팅부터 로그아웃 뒤까지 계속 돈다."),
            "marks": ["부팅", "로그인", "로그아웃"],
            "lanes": [("enable한 시스템 서비스", "/etc/systemd/system", "all"),
                      ("타이머의 서비스, cron 작업", "*.timer, /etc/cron.d", "ticks"),
                      ("사용자 유닛, linger 끔", "~/.config/systemd/user", "login"),
                      ("사용자 유닛, linger 켬", "+ /var/lib/systemd/linger", "all")],
            "note": ["막대는 도는 동안, 점은 정해진 시각.", "사용자 유닛도 enable해 둔 경우다."],
        },
    },
    "en": {
        "origin": {
            "title": "The two parts of autostart and the origin of each",
            "desc": ("In each pair, the upper box is the configuration file and the lower box is the file it runs. Five cases: both belong to a "
                     "package and are unchanged; only the executable's content changed; a configuration outside packages calls a packaged shell; "
                     "the kubelet, with both parts outside packages but put there by the node image; and lab-clock, with both parts outside "
                     "packages and added by a person. The package records give the same answer for the last two."),
            "same": "package {}, unchanged", "changed": "package {}, content changed", "none": "not in a package",
            "config": "config", "program": "runs",
            "notes": ["Both as the package installed them", "Missed if you ask only about the config",
                      "Missed if you ask only about the program", "Normal: came with the kind node image",
                      "Added in the lab. Same answer as 4"],
        },
        "chain": {
            "title": "The path from boot to the executable",
            "desc": ("The path runs from top to bottom. systemd, which is PID 1, activates default.target, an alias for the boot goal. "
                     "multi-user.target is activated directly or through graphical.target. The multi-user.target.wants directory has a link only for lab-clock.service. systemd reads the unit file the "
                     "link points to and runs /usr/local/bin/lab-clock from its ExecStart. lab-manual.service has a unit file but no link, so "
                     "boot does not reach it."),
            "pid1": "first program the kernel runs", "default": "alias for the boot goal", "multi": "directly or via graphical.target",
            "wants": "where enable puts links", "link": "link", "nolink": "no link",
            "unit": "unit file", "exec": "the program that runs", "start": "ExecStart=", "never": ["nothing calls it,", "so it does not run"],
        },
        "order": {
            "title": "Order of unit directories: overriding and extending",
            "desc": ("The upper half shows overriding. systemd looks for systemd-tmpfiles-clean.timer from the highest-priority directory, reads the "
                     "file in /etc and does not read the original with the same name in /usr/lib. The lower half shows extending. For "
                     "systemd-tmpfiles-clean.service it reads the original in /usr/lib first and then the drop-in lab.conf in /etc, so both the "
                     "original ExecStart and the drop-in's ExecStartPost run."),
            "a": "Override: same name, only one is read", "b": "Extend: fragments follow the original",
            "find": "search order", "read": "only this one is read", "empty": "no unit with this name", "hidden": "original exists, not read",
            "first": "1. original", "second": "2. drop-in", "merged": "Merged result: both run",
        },
        "time": {
            "title": "When does it run: boot, login or a scheduled time",
            "desc": ("Four time lines run from left to right through boot, login and logout. An enabled system service runs from boot onward. "
                     "A service started by a timer and a cron job run at each scheduled time. A unit of a user with linger off runs only from login "
                     "to logout. A unit of a user with linger on runs from boot until after logout."),
            "marks": ["boot", "login", "logout"],
            "lanes": [("Enabled system service", "/etc/systemd/system", "all"),
                      ("Timer's service, cron job", "*.timer, /etc/cron.d", "ticks"),
                      ("User unit, linger off", "~/.config/systemd/user", "login"),
                      ("User unit, linger on", "+ /var/lib/systemd/linger", "all")],
            "note": ["Bar: running. Dot: a scheduled time.", "The user units are enabled too."],
        },
    },
}

# (configuration name, state, package), (executable name, state, package)
ORIGIN_ROWS = [
    (("systemd-tmpfiles-clean.service", "same", "systemd"), ("systemd-tmpfiles", "same", "systemd")),
    (("systemd-tmpfiles-clean.service", "same", "systemd"), ("systemd-tmpfiles", "changed", "systemd")),
    (("….service.d/lab.conf", "none", ""), ("/bin/sh", "same", "dash")),
    (("kubelet.service", "none", ""), ("/usr/bin/kubelet", "none", "")),
    (("lab-clock.service", "none", ""), ("/usr/local/bin/lab-clock", "none", "")),
]


def text(x, y, value, cls="t", anchor="start"):
    return f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{esc(value)}</text>'


def box(x, y, w, h, cls=""):
    return f'<rect class="card {cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'


def down(x, y1, y2, cls=""):
    return (f'<path class="line {cls}" d="M{x} {y1}V{y2}"/>'
            f'<path class="line{" hot" if cls == "hot" else ""}" d="M{x - 6} {y2 - 9}L{x} {y2}L{x + 6} {y2 - 9}"/>')


def named(x, y, w, name, note, cls=""):
    """A 54-unit card with a monospace name and one note line."""
    return box(x, y, w, 54, cls) + text(x + 12, y + 23, name, "t m") + text(x + 12, y + 43, note, "s")


def origin(k):
    o, y = [], 0
    for i, (config, program) in enumerate(ORIGIN_ROWS):
        y = 14 + i * 172
        o.append(text(PAD, y + 16, f'{i + 1}. {k["notes"][i]}', "h"))
        for part, role, top in ((config, "config", y + 28), (program, "program", y + 98)):
            name, state, package = part
            hot = state == "changed"
            o.append(box(PAD, top, INNER, 54, "hot" if hot else state))
            o.append(text(PAD + 12, top + 23, name, "t m"))
            o.append(text(PAD + 12, top + 43, k[state].format(package), "s hot-t" if hot else "s"))
            o.append(text(W - PAD - 12, top + 23, k[role], "s", "end"))
        o.append(down(W / 2, y + 84, y + 96))
    return y + 168, o


def chain(k):
    half = (INNER - 16) // 2
    right = PAD + half + 16
    lx, rx = PAD + half / 2, right + half / 2
    o = [named(PAD, 14, INNER, "systemd (PID 1)", k["pid1"]), down(W / 2, 70, 90),
         named(PAD, 92, INNER, "default.target", k["default"]), down(W / 2, 148, 168),
         named(PAD, 170, INNER, "multi-user.target", k["multi"]), down(W / 2, 226, 246)]
    # the .wants directory with one link in it
    o += [box(PAD, 248, INNER, 106), text(PAD + 12, 271, "multi-user.target.wants/", "t m"), text(PAD + 12, 291, k["wants"], "s"),
          box(PAD + 12, 302, half - 18, 40, "hot"), text(lx, 327, k["link"], "s hot-t", "middle"),
          box(right + 6, 302, half - 18, 40, "none"), text(rx, 327, k["nolink"], "s", "middle")]
    o += [down(lx, 344, 380, "hot"),
          named(PAD, 382, half, "lab-clock.service", k["unit"]), named(right, 382, half, "lab-manual.service", k["unit"], "none"),
          down(lx, 438, 484, "hot"), text(lx + 12, 465, k["start"], "s m"),
          named(PAD, 486, 262, "/usr/local/bin/lab-clock", k["exec"], "hot"),
          text(W - PAD, 462, k["never"][0], "s", "end"), text(W - PAD, 480, k["never"][1], "s", "end")]
    return 556, o


def order(k):
    o = [text(PAD, 30, k["a"], "h"), text(PAD, 52, "systemd-tmpfiles-clean.timer", "s m")]
    rows = [("/etc/systemd/system", k["read"], "hot"), ("/run/systemd/system", k["empty"], "none"),
            ("/usr/local/lib/systemd/system", k["empty"], "none"), ("/usr/lib/systemd/system", k["hidden"], "")]
    x, w = PAD + 40, INNER - 40
    for i, (path, note, cls) in enumerate(rows):
        y = 66 + i * 62
        o += [box(x, y, w, 54, cls), text(x + 12, y + 23, path, "t m"), text(x + 12, y + 43, note, "s hot-t" if cls == "hot" else "s")]
    o += [down(PAD + 7, 70, 302),
          f'<text class="s" transform="translate({PAD + 26} 186) rotate(-90)" text-anchor="middle">{esc(k["find"])}</text>']
    y = 354
    o += [text(PAD, y, k["b"], "h"), text(PAD, y + 22, "systemd-tmpfiles-clean.service", "s m")]
    for top, label, path, line in ((y + 36, k["first"], "/usr/lib/systemd/system", "ExecStart=systemd-tmpfiles --clean"),
                                   (y + 134, k["second"], "/etc/…/….service.d/lab.conf", "ExecStartPost=/bin/sh -c '…'")):
        o += [box(PAD, top, INNER, 78), text(PAD + 12, top + 22, label, "s hot-t"), text(PAD + 12, top + 43, path, "t m"),
              text(PAD + 12, top + 65, line, "s m")]
    o += [down(W / 2, y + 115, y + 132), down(W / 2, y + 213, y + 230), box(PAD, y + 232, INNER, 84, "hot"),
          text(PAD + 12, y + 254, k["merged"], "s hot-t"), text(PAD + 12, y + 276, "ExecStart: systemd-tmpfiles --clean", "t m"),
          text(PAD + 12, y + 299, "ExecStartPost: /bin/sh -c '…'", "t m")]
    return y + 330, o


def timeline(k):
    marks = (PAD + 8, 152, 294)
    end, top, lane = W - PAD, 48, 92
    bottom = top + lane * 4
    o = []
    for i, (x, label) in enumerate(zip(marks, k["marks"])):
        o += [text(x, 28, label, "h", "start" if i == 0 else "middle"), f'<path class="guide" d="M{x} 38V{bottom - 6}"/>']
    for i, (name, path, kind) in enumerate(k["lanes"]):
        y = top + lane * i
        bar = y + 56
        o += [f'<rect class="paper" x="{PAD}" y="{y + 4}" width="{INNER}" height="42"/>',
              text(PAD, y + 19, name), text(PAD, y + 39, path, "s m"),
              f'<path class="line none" d="M{marks[0]} {bar + 9}H{end}"/>']
        if kind == "ticks":
            o += [f'<circle class="bar" cx="{x}" cy="{bar + 9}" r="8"/>' for x in (88, 209, 330)]
        else:
            x1, x2 = (marks[0], end) if kind == "all" else (marks[1], marks[2])
            o.append(f'<rect class="bar" x="{x1}" y="{bar}" width="{x2 - x1}" height="18" rx="4"/>')
    o += [text(PAD, bottom + 18 + 20 * i, line, "s") for i, line in enumerate(k["note"])]
    return bottom + 54, o


FIGURES = (("origin", origin), ("chain", chain), ("order", order), ("time", timeline))


def build(lang, key, draw):
    k = COPY[lang][key]
    height, body = draw(k)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" '
        f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
        f'<title id="title">{esc(k["title"])}</title><desc id="desc">{esc(k["desc"])}</desc>', STYLE,
        f'<rect class="paper" width="{W}" height="{height}"/>', *body, "</svg>"]) + "\n"


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in COPY:
        for n, (key, draw) in enumerate(FIGURES):
            path = os.path.join(root, lang, ".gitbook", "assets", f"{lang}-basics-07-systemd-autostart-file-origin-{n}.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(build(lang, key, draw))
            print(path)
