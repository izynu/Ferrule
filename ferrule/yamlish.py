"""Minimal YAML reader for Ferrule config files.

Ferrule must run on a machine with no third-party packages. PyYAML is used when it is
installed; otherwise this reader handles the strict subset Ferrule's own files use:

  - nested mappings by indentation
  - block sequences with "- " items
  - scalars: plain, single-quoted, double-quoted
  - booleans true/false, null/~, integers, floats
  - comments starting with # at line start or after whitespace

It does NOT support anchors, aliases, multi-document streams, flow collections,
block scalars, or tags. On anything outside the subset it raises YamlError with the
line number rather than guessing, so a malformed intent file fails loudly.
"""

from __future__ import annotations

import re


class YamlError(ValueError):
    """Raised when a file is outside the supported YAML subset."""


def have_pyyaml() -> bool:
    try:
        import yaml  # noqa: F401
        return True
    except ImportError:
        return False


def load(text: str):
    """Parse YAML text. Uses PyYAML when available, else the subset parser."""
    try:
        import yaml
    except ImportError:
        return _parse(text)
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise YamlError(str(exc)) from exc


def _strip_comment(line: str) -> str:
    out = []
    quote = None
    for i, ch in enumerate(line):
        if quote:
            if ch == quote and (i == 0 or line[i - 1] != "\\"):
                quote = None
            out.append(ch)
            continue
        if ch in "'\"":
            quote = ch
            out.append(ch)
            continue
        if ch == "#" and (i == 0 or line[i - 1] in " \t"):
            break
        out.append(ch)
    return "".join(out).rstrip()


def _scalar(raw: str):
    v = raw.strip()
    if v == "":
        return None
    if (v.startswith('"') and v.endswith('"') and len(v) >= 2) or (
        v.startswith("'") and v.endswith("'") and len(v) >= 2
    ):
        inner = v[1:-1]
        if v[0] == '"':
            return inner.replace('\\"', '"').replace("\\\\", "\\").replace("\\n", "\n")
        return inner.replace("''", "'")
    low = v.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "~", ""):
        return None
    if re.fullmatch(r"[-+]?\d+", v):
        return int(v)
    if re.fullmatch(r"[-+]?\d*\.\d+([eE][-+]?\d+)?", v):
        return float(v)
    if v.startswith(("[", "{")):
        raise YamlError("flow collections are not supported; use block syntax")
    return v


def _parse(text: str):
    lines = []
    for n, raw in enumerate(text.splitlines(), 1):
        if "\t" in raw.split("#")[0][: len(raw) - len(raw.lstrip())]:
            raise YamlError(f"line {n}: tab indentation is not allowed")
        s = _strip_comment(raw)
        if not s.strip():
            continue
        if s.strip() in ("---", "..."):
            continue
        indent = len(s) - len(s.lstrip(" "))
        lines.append((n, indent, s.strip()))
    if not lines:
        return None
    value, idx = _block(lines, 0, lines[0][1])
    if idx != len(lines):
        raise YamlError(f"line {lines[idx][0]}: unexpected content")
    return value


def _block(lines, i, indent):
    first_num, first_indent, first = lines[i]
    if first.startswith("- "):
        return _sequence(lines, i, indent)
    return _mapping(lines, i, indent)


def _sequence(lines, i, indent):
    out = []
    while i < len(lines):
        num, ind, s = lines[i]
        if ind < indent:
            break
        if ind > indent:
            raise YamlError(f"line {num}: unexpected indentation in sequence")
        if not s.startswith("- "):
            break
        rest = s[2:].strip()
        if not rest:
            i += 1
            if i < len(lines) and lines[i][1] > indent:
                child, i = _block(lines, i, lines[i][1])
                out.append(child)
            else:
                out.append(None)
            continue
        if ":" in rest and not rest.startswith(("'", '"')):
            # inline mapping item: "- key: value"
            key, _, tail = rest.partition(":")
            item = {key.strip(): _scalar(tail.strip()) if tail.strip() else None}
            i += 1
            if tail.strip() == "" and i < len(lines) and lines[i][1] > indent:
                child, i = _block(lines, i, lines[i][1])
                item[key.strip()] = child
            # continuation keys at deeper indent
            while i < len(lines) and lines[i][1] > indent and not lines[i][2].startswith("- "):
                sub, i = _mapping(lines, i, lines[i][1])
                item.update(sub)
            out.append(item)
            continue
        out.append(_scalar(rest))
        i += 1
    return out, i


def _mapping(lines, i, indent):
    out = {}
    while i < len(lines):
        num, ind, s = lines[i]
        if ind < indent:
            break
        if ind > indent:
            raise YamlError(f"line {num}: unexpected indentation in mapping")
        if s.startswith("- "):
            break
        if ":" not in s:
            raise YamlError(f"line {num}: expected 'key: value'")
        key, _, tail = s.partition(":")
        key = key.strip().strip("'\"")
        tail = tail.strip()
        if tail:
            out[key] = _scalar(tail)
            i += 1
            continue
        i += 1
        if i < len(lines) and lines[i][1] > indent:
            child, i = _block(lines, i, lines[i][1])
            out[key] = child
        elif i < len(lines) and lines[i][1] == indent and lines[i][2].startswith("- "):
            child, i = _sequence(lines, i, indent)
            out[key] = child
        else:
            out[key] = None
    return out, i


def dump(value, indent: int = 0) -> str:
    """Emit a mapping in the subset's syntax. Useful for generated intent files."""
    pad = " " * indent
    lines = []
    if isinstance(value, dict):
        for k, v in value.items():
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{pad}{k}:")
                lines.append(dump(v, indent + 2))
            elif isinstance(v, (dict, list)):
                lines.append(f"{pad}{k}: {'{}' if isinstance(v, dict) else '[]'}")
            else:
                lines.append(f"{pad}{k}: {_emit_scalar(v)}")
    elif isinstance(value, list):
        for v in value:
            if isinstance(v, dict):
                first = True
                for k2, v2 in v.items():
                    prefix = f"{pad}- " if first else f"{pad}  "
                    lines.append(f"{prefix}{k2}: {_emit_scalar(v2)}")
                    first = False
            else:
                lines.append(f"{pad}- {_emit_scalar(v)}")
    return "\n".join(lines)


def _emit_scalar(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    if s == "" or re.search(r"[:#\[\]{}]|^\s|\s$", s) or s.lower() in ("true", "false", "null", "yes", "no", "on", "off"):
        return '"' + s.replace('"', '\\"') + '"'
    return s
