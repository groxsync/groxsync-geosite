"""Учитываем приоритет ProxySites перед DirectSites в Happ и INCY только в копии для Xray."""

from pathlib import Path

from check_duplicates import PAGES_CHECKER, parse_rules


def main():
    data = Path("community/data")
    github = data / "github"
    checkers = data / "ip-checkers"
    if not github.is_file() or not checkers.is_file():
        return
    entries = parse_rules(checkers.read_text(encoding="utf-8-sig").splitlines())
    if not any((kind, value) == ("domain", PAGES_CHECKER) for (kind, value, _), _ in entries):
        return

    lines = github.read_text(encoding="utf-8-sig").splitlines()
    pages_lines = [number for (kind, value, _), number in parse_rules(lines)
                   if (kind, value) == ("domain", "github.io")]
    if not pages_lines:
        return

    label = PAGES_CHECKER.split(".")[0]
    # RE2 не поддерживает отрицательный просмотр вперёд. Пропускаем все
    # имена другой длины или с несовпадением хотя бы в одной позиции.
    # Проверяем только метку непосредственно перед github.io.
    n = len(label)
    other = [rf"[^.]{{1,{n - 1}}}", rf"[^.]{{{n + 1},}}"]
    for i, char in enumerate(label):
        other.append(rf"{label[:i]}[^.{char}][^.]*")
    pages = rf"^(?:(?:[^.]+\.)*(?:{'|'.join(other)})\.)?github\.io$"

    for number in pages_lines:
        line = lines[number - 1].strip()
        lines[number - 1] = "regexp:" + pages + line[len("domain:github.io"):]
    github.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
