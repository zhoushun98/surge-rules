"""合成 Claude.list 和 AI.list。

上游是 v2fly/domain-list-community，ChatGPT 语音的 IP 取自 OpenAI 官方清单，
再加上 custom/ 里手写的补充，去掉 custom/exclude.txt 里的域名。
任何来源取不到、或内容看着不对，都直接报错退出，旧名单原样保留。
"""

import ipaddress
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UPSTREAM = "https://raw.githubusercontent.com/v2fly/domain-list-community/master/data/"
VOICE_IP = "https://openai.com/chatgpt-voice.json"

UPSTREAM_TYPES = {"domain": "DOMAIN-SUFFIX", "full": "DOMAIN", "keyword": "DOMAIN-KEYWORD"}
DOMAIN_TYPES = ["DOMAIN-KEYWORD", "DOMAIN-WILDCARD", "DOMAIN-SUFFIX", "DOMAIN"]
IP_TYPES = ["IP-CIDR", "IP-CIDR6", "IP-ASN"]

# 防误伤：这些网站不该被任何一条规则命中，命中了就是收错了
GUARD = """
github.com api.github.com raw.githubusercontent.com
www.google.com accounts.google.com www.googleapis.com storage.googleapis.com fonts.gstatic.com www.youtube.com
www.microsoft.com login.microsoftonline.com outlook.office.com www.bing.com portal.azure.com
www.apple.com gateway.icloud.com
js.stripe.com api.stripe.com m.stripe.network www.paypal.com api.braintreegateway.com
t.me web.telegram.org www.tiktok.com x.com discord.com www.facebook.com
s3.amazonaws.com console.aws.amazon.com www.cloudflare.com challenges.cloudflare.com vercel.com
auth0.com sentry.io api.intercom.io cdn.workos.com api.statsig.com
www.baidu.com www.taobao.com www.qq.com www.bilibili.com
""".split()


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "surge-rules"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8")
        except OSError as error:
            if attempt == 2:
                sys.exit(f"取不到 {url}：{error}")
            time.sleep(5)


def read_lines(text):
    lines = (line.split("#")[0].strip() for line in text.splitlines())
    return [line for line in lines if line]


def upstream(name):
    """展开上游的一份名单（含引用的子名单）。正则 Surge 不支持，跳过。"""
    rules, includes = set(), []
    for line in read_lines(fetch(UPSTREAM + name)):
        entry, *attributes = line.split()
        kind, colon, value = entry.partition(":")
        if not colon:
            kind, value = "domain", entry
        if kind == "include":
            if attributes:
                sys.exit(f"上游 {name} 用了没处理过的写法：{line}")
            includes.append(value)
        elif kind != "regexp":
            rules.add((UPSTREAM_TYPES[kind], value.lower()))
    with ThreadPoolExecutor() as pool:
        return rules.union(*pool.map(upstream, includes))


def custom(name):
    rules = set()
    for line in read_lines((ROOT / "custom" / name).read_text(encoding="utf-8")):
        kind, _, rest = line.partition(",")
        value = rest.split(",")[0].strip().lower()
        if kind not in DOMAIN_TYPES + IP_TYPES or not value:
            sys.exit(f"custom/{name} 这一行写错了：{line}")
        rules.add((kind, value))
    return rules


def voice_ip():
    prefixes = [value for item in json.loads(fetch(VOICE_IP))["prefixes"] for value in item.values()]
    if len(prefixes) < 100:
        sys.exit(f"ChatGPT 语音 IP 只有 {len(prefixes)} 条，清单可能改版了")
    networks = (ipaddress.ip_network(prefix) for prefix in prefixes)
    return {("IP-CIDR" if network.version == 4 else "IP-CIDR6", str(network)) for network in networks}


def matches(rule, host):
    kind, value = rule
    if kind == "DOMAIN":
        return host == value
    if kind == "DOMAIN-SUFFIX":
        return host == value or host.endswith("." + value)
    if kind == "DOMAIN-KEYWORD":
        return value in host
    return kind == "DOMAIN-WILDCARD" and fnmatchcase(host, value)


def is_covered(rule, others):
    """这条规则的范围，是不是已经被别的更宽的规则包含。"""
    kind, value = rule
    if kind not in ("DOMAIN", "DOMAIN-SUFFIX"):
        return False
    wider = ["DOMAIN-SUFFIX", "DOMAIN-KEYWORD"] + (["DOMAIN-WILDCARD"] if kind == "DOMAIN" else [])
    return any(other != rule and other[0] in wider and matches(other, value) for other in others)


def sort_key(rule):
    kind, value = rule
    order = (DOMAIN_TYPES + IP_TYPES).index(kind)
    return (order, ipaddress.ip_network(value)) if kind.startswith("IP-CIDR") else (order, value)


def render(name, note, rules):
    """检查一份名单，没问题就返回文件内容，不写入。"""
    for rule in rules:
        for host in GUARD:
            if matches(rule, host):
                sys.exit(f"{name} 里的 {','.join(rule)} 会误伤 {host}，没有更新")
    lines = [f"# {note}", "# 自动生成，不要直接改：补充写在 custom/，见 README"]
    for kind, value in sorted(rules, key=sort_key):
        lines.append(f"{kind},{value}" + (",no-resolve" if kind in IP_TYPES else ""))
    return "\n".join(lines) + "\n"


def main():
    claude_upstream, ai_upstream = upstream("anthropic"), upstream("category-ai-!cn")
    if len(claude_upstream) < 10 or len(ai_upstream) < 150:
        sys.exit(f"上游条目太少（Claude {len(claude_upstream)}，AI {len(ai_upstream)}），可能改版了")

    unwanted = [("DOMAIN-SUFFIX", domain) for domain in read_lines((ROOT / "custom/exclude.txt").read_text(encoding="utf-8"))]
    ai_upstream = {rule for rule in ai_upstream if not any(matches(domain, rule[1]) for domain in unwanted)}

    claude = claude_upstream | custom("claude.txt")
    ai = ai_upstream | custom("ai.txt") | voice_ip()
    claude = {rule for rule in claude if not is_covered(rule, claude)}
    ai = {rule for rule in ai - claude if not is_covered(rule, ai | claude)}

    # 两份都检查通过才写入，免得只更新一半
    lists = {
        "Claude.list": render("Claude.list", "Claude / Anthropic", claude),
        "AI.list": render("AI.list", "Claude 以外的海外 AI，要放在 Claude.list 后面", ai),
    }
    for name, text in lists.items():
        (ROOT / name).write_text(text, encoding="utf-8")
        print(f"{name}：{len(read_lines(text))} 条")


if __name__ == "__main__":
    main()
