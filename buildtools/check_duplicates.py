"""Проверка повторов внутри каждой категории geosite без изменения исходников."""

import re
from pathlib import Path


def duplicates(lines):
    first = {}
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
        rule = kind, value, attrs
        if rule in first:
            yield number, first[rule], "повтор"
        else:
            first[rule] = number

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


def main():
    files = sorted(path for path in Path("data").iterdir() if path.is_file())
    count = 0
    for path in files:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        for number, original, reason in duplicates(lines):
            print(f"{path.as_posix()}:{number} {lines[number - 1].strip()} — "
                  f"{reason} ({path.as_posix()}:{original} {lines[original - 1].strip()})")
            count += 1
    print(f"Проверено категорий: {len(files)}. Лишних правил: {count}.")
    return int(count > 0)


if __name__ == "__main__":
    raise SystemExit(main())
