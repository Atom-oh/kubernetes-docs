#!/usr/bin/env python3
"""Line-art static SVGs for the four "AWS IPv6 and VPC connectivity" pages.

Writes <repo>/<lang>/.gitbook/assets/<lang>-networking-09-aws-ipv6-vpc-part<N>-0.svg
"""
import os
import sys
from html import escape as esc

STYLE = """<style>
  svg{--paper:#f7f1e3;--ink:#2b2724;--soft:#5f574f;--accent:#b93a0a;--blue:#1864ab;--green:#2b6e3f;--wash:#eadfc5}
  @media (prefers-color-scheme:dark){svg{--paper:#1e2240;--ink:#ece6d6;--soft:#b3b9d2;--accent:#ff8b5e;--blue:#8cc8ff;--green:#8fdba6;--wash:#2b3160}}
  .paper{fill:var(--paper)} .wash{fill:var(--wash)}
  .card{fill:var(--paper);stroke:var(--ink);stroke-width:2;stroke-linejoin:round}
  .card.bl{stroke:var(--blue)} .card.acc{stroke:var(--accent)} .card.gr{stroke:var(--green)}
  .zone{fill:none;stroke:var(--soft);stroke-width:1.5;stroke-dasharray:5 5}
  .line{fill:none;stroke:var(--ink);stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
  .line.bl{stroke:var(--blue)} .line.acc{stroke:var(--accent)} .line.gr{stroke:var(--green)}
  .head{fill:var(--ink)} .head.bl{fill:var(--blue)} .head.acc{fill:var(--accent)} .head.gr{fill:var(--green)}
  .h{fill:var(--ink);font-size:18px;font-weight:700}
  .t{fill:var(--ink);font-size:15px;font-weight:600} .s{fill:var(--soft);font-size:13px}
  .m{fill:var(--ink);font-size:17px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
</style>"""


def text(x, y, cls, value, anchor="start"):
    return f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{esc(value)}</text>'


def card(x, y, w, h, cls, lines, fill="card"):
    """A box whose first line is the title and the rest are small notes."""
    o = [f'<rect class="{fill} {cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/>']
    first = y + (h - (len(lines) - 1) * 19) / 2 + 5
    for i, line in enumerate(lines):
        o.append(text(x + w / 2, first + i * 19, "s" if i else "t", line, "middle"))
    return "".join(o)


def arrow(points, cls="ink", both=False):
    """Orthogonal polyline with a head at the last point (and the first if both)."""
    def head(tip, prev):
        (x, y), (px, py) = tip, prev
        if x == px:
            d = 11 if y > py else -11
            return f'<path class="head {cls}" d="M{x} {y} l-6 {-d} l12 0 z"/>'
        d = 11 if x > px else -11
        return f'<path class="head {cls}" d="M{x} {y} l{-d} -6 l0 12 z"/>'

    path = "M" + " L".join(f"{x} {y}" for x, y in points)
    o = [f'<path class="line {cls}" d="{path}"/>', head(points[-1], points[-2])]
    if both:
        o.append(head(points[0], points[1]))
    return "".join(o)


def svg(w, h, title, desc, body):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
        f'aria-labelledby="title desc" font-family="system-ui,-apple-system,\'Noto Sans KR\',\'Apple SD Gothic Neo\',sans-serif">',
        f'<title id="title">{esc(title)}</title><desc id="desc">{esc(desc)}</desc>', STYLE,
        f'<rect class="paper" width="{w}" height="{h}"/>', *body, "</svg>"]) + "\n"


def fig1(L):
    k = {
        "ko": dict(title="IPv6 주소의 prefix, subnet ID, interface ID",
                   desc="128 bit 주소 2001:db8:1234:1a01::15를 나눈 그림. 앞 56 bit는 VPC CIDR, 다음 8 bit는 subnet ID, 뒤 64 bit는 interface ID다. /56 하나에서 /64 subnet 256개가 나온다.",
                   a="VPC CIDR /56", b="subnet ID 8 bit", c="interface ID 64 bit",
                   n1="앞 64 bit = subnet prefix (/64)", n2="/56 → /64 subnet 2^8 = 256개 (1a00 … 1aff)"),
        "en": dict(title="Prefix, subnet ID and interface ID in an IPv6 address",
                   desc="The 128-bit address 2001:db8:1234:1a01::15 split into parts. The first 56 bits are the VPC CIDR, the next 8 bits the subnet ID, and the last 64 bits the interface ID. One /56 yields 256 /64 subnets.",
                   a="VPC CIDR /56", b="subnet ID, 8 bits", c="interface ID, 64 bits",
                   n1="first 64 bits = subnet prefix (/64)", n2="/56 → 2^8 = 256 /64 subnets (1a00 … 1aff)"),
    }[L]
    o = [card(30, 50, 290, 60, "bl", ["2001:db8:1234:1a"]),
         card(320, 50, 120, 60, "acc", ["01"]),
         card(440, 50, 250, 60, "gr", ["0000:0000:0000:0015"]),
         text(175, 36, "s", k["a"], "middle"), text(380, 36, "s", k["b"], "middle"),
         text(565, 36, "s", k["c"], "middle"),
         '<path class="line" d="M30 124 v10 H440 v-10"/>',
         text(235, 158, "t", k["n1"], "middle"),
         text(360, 196, "m", "2001:db8:1234:1a01::15/64", "middle"),
         text(360, 226, "s", k["n2"], "middle")]
    return svg(720, 248, k["title"], k["desc"], o)


def fig2(L):
    k = {
        "ko": dict(title="VPC의 세 가지 subnet과 IPv6 인터넷 경로",
                   desc="VPC 안에 public dual-stack subnet, private dual-stack subnet, IPv6-only subnet이 있다. public subnet은 ::/0을 internet gateway로 보낸다. private subnet은 ::/0을 egress-only internet gateway로 보낸다. IPv6-only subnet은 ::/0은 egress-only internet gateway로, 64:ff9b::/96은 public subnet의 NAT gateway로 보내고, NAT gateway가 IPv4로 변환해 internet gateway로 내보낸다.",
                   pub=["Public subnet (dual-stack)", "::/0 → IGW", "NAT gateway"],
                   pri=["Private subnet (dual-stack)", "::/0 → EIGW"],
                   v6=["IPv6-only subnet (DNS64)", "::/0 → EIGW", "64:ff9b::/96 → NAT gateway"],
                   igw=["Internet gateway", "양방향, IPv6 NAT 없음"], eigw=["Egress-only IGW", "outbound만, stateful"],
                   net=["Internet"], nat="NAT64"),
        "en": dict(title="Three VPC subnet types and their IPv6 internet paths",
                   desc="A VPC with a public dual-stack subnet, a private dual-stack subnet and an IPv6-only subnet. The public subnet sends ::/0 to the internet gateway. The private subnet sends ::/0 to the egress-only internet gateway. The IPv6-only subnet sends ::/0 to the egress-only internet gateway and 64:ff9b::/96 to the NAT gateway in the public subnet, which translates to IPv4 and leaves through the internet gateway.",
                   pub=["Public subnet (dual-stack)", "::/0 → IGW", "NAT gateway"],
                   pri=["Private subnet (dual-stack)", "::/0 → EIGW"],
                   v6=["IPv6-only subnet (DNS64)", "::/0 → EIGW", "64:ff9b::/96 → NAT gateway"],
                   igw=["Internet gateway", "both ways, no IPv6 NAT"], eigw=["Egress-only IGW", "outbound only, stateful"],
                   net=["Internet"], nat="NAT64"),
    }[L]
    o = ['<rect class="zone" x="16" y="30" width="390" height="350" rx="10"/>', text(30, 22, "h", "VPC"),
         card(70, 50, 300, 82, "bl", k["pub"]), card(70, 160, 300, 70, "gr", k["pri"]),
         card(70, 280, 300, 82, "acc", k["v6"]),
         card(450, 60, 180, 66, "bl", k["igw"]), card(450, 210, 180, 66, "gr", k["eigw"]),
         card(670, 140, 90, 60, "ink", k["net"]),
         arrow([(370, 92), (450, 92)], "bl", both=True),
         arrow([(630, 92), (715, 92), (715, 140)], "bl", both=True),
         arrow([(370, 195), (420, 195), (420, 232), (450, 232)], "gr"),
         arrow([(370, 300), (420, 300), (420, 256), (450, 256)], "gr"),
         arrow([(630, 243), (715, 243), (715, 200)], "gr"),
         arrow([(70, 320), (40, 320), (40, 92), (70, 92)], "acc"),
         text(48, 250, "s", k["nat"])]
    return svg(780, 396, k["title"], k["desc"], o)


def fig3(L):
    k = {
        "ko": dict(title="VPC를 다른 network와 서비스에 연결하는 IPv6 경로",
                   desc="가운데 dual-stack VPC에서 네 방향으로 연결한다. VPC 간은 peering, Transit Gateway, Cloud WAN. on-premises는 Site-to-Site VPN과 Direct Connect. 서비스는 VPC endpoint와 PrivateLink. client는 Elastic Load Balancing과 Route 53을 거친다.",
                   c=["Dual-stack VPC", "route table에 IPv6 route"],
                   a=["다른 VPC", "Peering / TGW / Cloud WAN", "TGW attachment: IPv6 support 켜기"],
                   b=["On-premises", "Site-to-Site VPN / Direct Connect", "IPv6 VPN은 TGW·Cloud WAN에서만"],
                   d=["AWS·partner 서비스", "VPC endpoint / PrivateLink", "IP address type: ipv6·dualstack"],
                   e=["Client", "ELB dualstack + Route 53 AAAA", "target group은 IPv4 또는 IPv6"]),
        "en": dict(title="IPv6 paths from a VPC to other networks and services",
                   desc="A dual-stack VPC in the middle connects four ways. Other VPCs: peering, Transit Gateway, Cloud WAN. On premises: Site-to-Site VPN and Direct Connect. Services: VPC endpoints and PrivateLink. Clients: Elastic Load Balancing and Route 53.",
                   c=["Dual-stack VPC", "IPv6 routes in route tables"],
                   a=["Other VPCs", "Peering / TGW / Cloud WAN", "enable IPv6 support on TGW attachment"],
                   b=["On premises", "Site-to-Site VPN / Direct Connect", "IPv6 VPN only on TGW / Cloud WAN"],
                   d=["AWS and partner services", "VPC endpoint / PrivateLink", "IP address type: ipv6, dualstack"],
                   e=["Clients", "dualstack ELB + Route 53 AAAA", "target group is IPv4 or IPv6"]),
    }[L]
    o = [card(270, 160, 220, 70, "bl", k["c"]),
         card(16, 24, 290, 82, "gr", k["a"]), card(454, 24, 290, 82, "acc", k["b"]),
         card(16, 284, 290, 82, "gr", k["d"]), card(454, 284, 290, 82, "acc", k["e"]),
         arrow([(310, 160), (310, 132), (160, 132), (160, 106)], "gr", both=True),
         arrow([(450, 160), (450, 132), (600, 132), (600, 106)], "acc", both=True),
         arrow([(310, 230), (310, 258), (160, 258), (160, 284)], "gr", both=True),
         arrow([(450, 230), (450, 258), (600, 258), (600, 284)], "acc", both=True)]
    return svg(760, 390, k["title"], k["desc"], o)


def fig4(L):
    k = {
        "ko": dict(title="EKS IPv6 cluster에서 Pod의 두 가지 outbound 경로",
                   desc="node 안의 Pod는 VPC CNI prefix에서 받은 IPv6 주소와 host-local IPv4 주소를 가진다. IPv6 목적지는 Pod의 IPv6 주소를 유지한 채 egress-only internet gateway로 나간다. IPv4 목적지는 host-local IPv4 주소가 node의 primary ENI IPv4 주소로 SNAT된 뒤 NAT gateway로 나간다.",
                   node="EKS node (dual-stack subnet)",
                   pod=["Pod", "eth0: IPv6 (/80 prefix)", "보조: host-local IPv4"],
                   snat=["node SNAT", "primary ENI IPv4"],
                   eigw=["Egress-only IGW", "Pod IPv6 주소 유지"], nat=["NAT gateway", "IPv4 주소 변환"],
                   v6="IPv6 목적지", v4="IPv4 목적지"),
        "en": dict(title="The two outbound paths of a Pod in an EKS IPv6 cluster",
                   desc="A Pod on a node has an IPv6 address from the VPC CNI prefix and a host-local IPv4 address. For IPv6 destinations it leaves through the egress-only internet gateway with its own IPv6 address. For IPv4 destinations the host-local IPv4 address is SNATed to the node primary ENI IPv4 address and leaves through the NAT gateway.",
                   node="EKS node (dual-stack subnet)",
                   pod=["Pod", "eth0: IPv6 (/80 prefix)", "extra: host-local IPv4"],
                   snat=["node SNAT", "primary ENI IPv4"],
                   eigw=["Egress-only IGW", "keeps Pod IPv6"], nat=["NAT gateway", "translates IPv4"],
                   v6="IPv6 destination", v4="IPv4 destination"),
    }[L]
    o = ['<rect class="zone" x="16" y="34" width="440" height="220" rx="10"/>', text(30, 24, "h", k["node"]),
         card(36, 90, 200, 100, "bl", k["pod"]), card(290, 160, 146, 66, "acc", k["snat"]),
         card(520, 52, 200, 66, "gr", k["eigw"]), card(520, 160, 200, 66, "acc", k["nat"]),
         arrow([(236, 108), (262, 108), (262, 85), (520, 85)], "gr"),
         arrow([(236, 183), (290, 183)], "acc"), arrow([(436, 193), (520, 193)], "acc"),
         text(350, 74, "s", k["v6"], "middle"), text(363, 248, "s", k["v4"], "middle")]
    return svg(740, 272, k["title"], k["desc"], o)


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..")
    for lang in ("ko", "en"):
        for n, fig in enumerate((fig1, fig2, fig3, fig4), start=1):
            path = os.path.join(root, lang, ".gitbook", "assets",
                                f"{lang}-networking-09-aws-ipv6-vpc-part{n}-0.svg")
            with open(path, "w", encoding="utf-8") as f:
                f.write(fig(lang))
            print(path)
