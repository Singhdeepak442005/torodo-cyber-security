"""Version comparison for the three package ecosystems."""
from __future__ import annotations

import re


def _semver_parts(v: str):
    v = v.strip()
    if v.startswith("v"):
        v = v[1:]
    v = v.split("+", 1)[0]
    core, sep, pre = v.partition("-")
    numbers = tuple(int(x) for x in core.split("."))
    return numbers, (pre.split(".") if sep else [])


def semver_compare(a: str, b: str) -> int:
    na, pa = _semver_parts(a)
    nb, pb = _semver_parts(b)
    if na != nb:
        return -1 if na < nb else 1
    if not pa and not pb:
        return 0
    if not pa:
        return 1
    if not pb:
        return -1
    for x, y in zip(pa, pb):
        if x == y:
            continue
        x_num, y_num = x.isdigit(), y.isdigit()
        if x_num and y_num:
            return -1 if int(x) < int(y) else 1
        if x_num and not y_num:
            return -1
        if y_num and not x_num:
            return 1
        return -1 if x < y else 1
    if len(pa) == len(pb):
        return 0
    return -1 if len(pa) < len(pb) else 1


_PEP440_RE = re.compile(
    r"""^\s*v?
    (?:(?P<epoch>[0-9]+)!)?
    (?P<release>[0-9]+(?:\.[0-9]+)*)
    (?:[-_.]?(?P<pre_l>alpha|beta|preview|pre|a|b|c|rc)[-_.]?(?P<pre_n>[0-9]+)?)?
    (?:(?:-(?P<post_n1>[0-9]+))|(?:[-_.]?(?P<post_l>post|rev|r)[-_.]?(?P<post_n2>[0-9]+)?))?
    (?:[-_.]?(?P<dev_l>dev)[-_.]?(?P<dev_n>[0-9]+)?)?
    (?:\+(?P<local>[a-zA-Z0-9._-]+))?
    \s*$""",
    re.VERBOSE | re.IGNORECASE,
)

_PRE_MAP = {
    "a": "a", "alpha": "a",
    "b": "b", "beta": "b",
    "c": "rc", "rc": "rc", "pre": "rc", "preview": "rc",
}


def _pep440_key(v: str):
    m = _PEP440_RE.match(v)
    if not m:
        raise ValueError(f"invalid PEP 440 version: {v!r}")
    epoch = int(m.group("epoch") or 0)
    release = [int(x) for x in m.group("release").split(".")]
    while len(release) > 1 and release[-1] == 0:
        release.pop()

    pre_l = m.group("pre_l")
    pre = (_PRE_MAP[pre_l.lower()], int(m.group("pre_n") or 0)) if pre_l else None

    if m.group("post_n1") is not None:
        post = int(m.group("post_n1"))
    elif m.group("post_l") is not None:
        post = int(m.group("post_n2") or 0)
    else:
        post = None

    dev = int(m.group("dev_n") or 0) if m.group("dev_l") else None

    if pre is None and post is None and dev is not None:
        pre_tag = (-1, "", 0)
    elif pre is not None:
        pre_order = {"a": 0, "b": 1, "rc": 2}[pre[0]]
        pre_tag = (0, pre_order, pre[1])
    else:
        pre_tag = (1, 0, 0)

    post_tag = (0, 0) if post is None else (1, post)
    dev_tag = (1, 0) if dev is None else (0, dev)
    return (epoch, tuple(release), pre_tag, post_tag, dev_tag)


def pep440_compare(a: str, b: str) -> int:
    ka = _pep440_key(a)
    kb = _pep440_key(b)
    if ka == kb:
        return 0
    return -1 if ka < kb else 1


def _deb_split(v: str):
    v = v.strip()
    if ":" in v:
        epoch_s, rest = v.split(":", 1)
        epoch = int(epoch_s)
    else:
        epoch, rest = 0, v
    if "-" in rest:
        upstream, revision = rest.rsplit("-", 1)
    else:
        upstream, revision = rest, "0"
    return epoch, upstream, revision


def _deb_order(c: str) -> int:
    if c == "~":
        return -1
    if c == "":
        return 0
    if c.isalpha():
        return ord(c)
    return ord(c) + 256


def _deb_cmp_part(a: str, b: str) -> int:
    i, j = 0, 0
    na, nb = len(a), len(b)
    while i < na or j < nb:
        while (i < na and not a[i].isdigit()) or (j < nb and not b[j].isdigit()):
            ca = a[i] if i < na and not a[i].isdigit() else ""
            cb = b[j] if j < nb and not b[j].isdigit() else ""
            oa, ob = _deb_order(ca), _deb_order(cb)
            if oa != ob:
                return -1 if oa < ob else 1
            if i < na and not a[i].isdigit():
                i += 1
            if j < nb and not b[j].isdigit():
                j += 1
        si = i
        while i < na and a[i].isdigit():
            i += 1
        sj = j
        while j < nb and b[j].isdigit():
            j += 1
        num_a = int(a[si:i]) if si < i else 0
        num_b = int(b[sj:j]) if sj < j else 0
        if num_a != num_b:
            return -1 if num_a < num_b else 1
    return 0


def deb_compare(a: str, b: str) -> int:
    ea, ua, ra = _deb_split(a)
    eb, ub, rb = _deb_split(b)
    if ea != eb:
        return -1 if ea < eb else 1
    c = _deb_cmp_part(ua, ub)
    if c != 0:
        return c
    return _deb_cmp_part(ra, rb)


COMPARATORS = {"jsreg": semver_compare, "pyreg": pep440_compare, "osdeb": deb_compare}


def compare(ecosystem: str, a: str, b: str) -> int:
    try:
        return COMPARATORS[ecosystem](a, b)
    except KeyError:
        raise ValueError(f"unknown ecosystem {ecosystem!r}") from None


def is_prerelease(ecosystem: str, v: str) -> bool:
    if ecosystem == "jsreg":
        return bool(_semver_parts(v)[1])
    if ecosystem == "pyreg":
        m = _PEP440_RE.match(v)
        return bool(m and (m.group("pre_l") or m.group("dev_l")))
    if ecosystem == "osdeb":
        _, upstream, _ = _deb_split(v)
        return "~" in upstream
    raise ValueError(f"unknown ecosystem {ecosystem!r}")


def normalise_name(ecosystem: str, name: str) -> str:
    n = name.strip().lower()
    if ecosystem == "pyreg":
        n = re.sub(r"[-_.]+", "-", n)
    return n
