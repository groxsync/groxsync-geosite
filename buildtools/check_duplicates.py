"""Проверка повторов и разрешённых пересечений geosite без изменения исходников."""

import json
import os
import re
from pathlib import Path


PAGES_CHECKER = "abrahamjuliot.github.io"


def warn(message):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::warning::{escaped}")
    else:
        print(f"Предупреждение: {message}")


def parse_rules(lines):
    for number, line in enumerate(lines, 1):
        # Внутри regexp двойной слеш может быть частью выражения.
        fields = re.split(r"(?:^|\s)//|#", line, maxsplit=1)[0].split()
        if not fields:
            continue
        kind, separator, value = fields[0].partition(":")
        if not separator:
            # В сборке sing-box имя без префикса становится ключевым словом.
            # Сравниваем такие записи только между собой.
            kind, value = "bare", kind
        elif kind not in {"domain", "full", "keyword", "regexp"} or not value:
            continue
        if kind != "regexp":
            value = value.lower()
        attrs = frozenset(field.lower() for field in fields[1:])
        yield (kind, value, attrs), number


def duplicates(path, lines, owners):
    first = {}
    for rule, number in parse_rules(lines):
        if rule in first:
            yield number, first[rule], "повтор"
        else:
            first[rule] = number
            kind, value, attrs = rule
            key = " ".join([f"{kind}:{value}", *sorted(attrs)])
            owners.setdefault(key, {})[path.name] = number

    # Родитель может стоять ниже. Ссылаемся на самое широкое правило,
    # которое останется в этом файле после удаления вложенных.
    for (kind, value, attrs), number in first.items():
        if kind not in {"domain", "full"}:
            continue
        labels = value.split(".")
        start = 1 if kind == "domain" else 0
        for index in range(len(labels) - 1, start - 1, -1):
            parent = first.get(("domain", ".".join(labels[index:]), attrs))
            if parent is not None:
                yield number, parent, "уже покрыто"
                break


def check_overlaps(owners):
    path = Path("buildtools/allowed_overlaps.json")
    allowed = json.loads(path.read_text(encoding="utf-8"))
    actual = {rule for rule, locations in owners.items() if len(locations) > 1}
    warnings = 0
    for rule in sorted(actual | allowed.keys()):
        locations = owners.get(rule, {})
        expected = sorted(allowed.get(rule, []))
        if rule in actual and sorted(locations) == expected:
            continue
        found = ", ".join(f"data/{name}:{line}" for name, line in locations.items())
        warn(f"{rule} — найдено: {found or 'нет'}, разрешено: {', '.join(expected) or 'нет'}")
        warnings += 1
    print(f"Точных пересечений: {len(actual)}. Расхождений со списком исключений: {warnings}.")
    return warnings


def check_direct_priorities(owners):
    # В DEFAULT групповые правила блокировки и прокси идут раньше DirectSites.
    direct = {"epicgames", "steam", "blizzard", "escapefromtarkov", "riot", "faceit", "origin", "ip-checkers"}
    earlier = {"win-spy", "torrent", "category-ads", "google-play", "github", "twitch-ads", "youtube", "telegram"}
    domains = {}
    for rule, locations in owners.items():
        kind, _, host = rule.split()[0].partition(":")
        if kind not in {"domain", "full"}:
            continue
        for category, number in locations.items():
            if category in direct or category in earlier:
                domains.setdefault(host, []).append((rule, category, number))

    warnings = 0
    for host, entries in domains.items():
        labels = host.split(".")
        for i in range(len(labels)):
            parent = ".".join(labels[i:])
            for rule, a, line_a in entries:
                for other, b, line_b in domains.get(parent, []):
                    if (a in direct) == (b in direct):
                        continue
                    if i and not other.startswith("domain:"):
                        continue
                    # Одинаковые имена сравниваем один раз. Точные дубли уже проверены.
                    if i == 0 and (a not in direct or rule == other):
                        continue
                    if (a, host, b, parent) == ("ip-checkers", PAGES_CHECKER, "github", "github.io"):
                        if rule.startswith("domain:"):  # Исключение из prepare_xray.py.
                            continue
                    warn(f"Конфликт DIRECT: data/{a}:{line_a} {rule} и data/{b}:{line_b} {other}")
                    warnings += 1
    return warnings


def main():
    files = sorted(path for path in Path("data").iterdir() if path.is_file())
    owners = {}
    count = 0
    for path in files:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        for number, original, reason in duplicates(path, lines, owners):
            print(f"{path.as_posix()}:{number} {lines[number - 1].strip()} — "
                  f"{reason} ({path.as_posix()}:{original} {lines[original - 1].strip()})")
            count += 1
    print(f"Проверено категорий: {len(files)}. Лишних правил: {count}.")
    warnings = check_overlaps(owners) + check_direct_priorities(owners)
    print(f"Предупреждений: {warnings}.")
    return int(count > 0)


if __name__ == "__main__":
    raise SystemExit(main())
