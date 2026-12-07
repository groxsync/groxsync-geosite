# Мердж апстрима v2fly/domain-list-community в существующие файлы data/.
# Правила:
# - include в апстриме разворачиваются рекурсивно
# - голые домены -> domain:, атрибуты (@cn, @ads и пр.) отрезаются
# - правило, уже существующее в любом файле data/, никуда не добавляется
# - microsoft последний в списке: не перехватывает чужие пересечения
# Запуск: py buildtools/merge_upstream.py
import io, os, sys

UP = os.path.join(os.environ['TEMP'], 'dlc-fresh', 'data')
DATA = 'data'

# (наш файл, апстримный файл) — порядок = приоритет захвата при пересечениях
MAPPING = [
    ('github', 'github'),
    ('google-deepmind', 'google-deepmind'),
    ('google-play', 'google-play'),
    ('youtube', 'youtube'),
    ('tiktok', 'tiktok'),
    ('apple', 'apple'),
    ('meta', 'meta'),
    ('blizzard', 'blizzard'),
    ('epicgames', 'epicgames'),
    ('escapefromtarkov', 'escapefromtarkov'),
    ('faceit', 'faceit'),
    ('origin', 'origin'),
    ('pinterest', 'pinterest'),
    ('riot', 'riot'),
    ('spotify', 'spotify'),
    ('steam', 'steam'),
    ('telegram', 'telegram'),
    ('twitch', 'twitch'),
    ('microsoft', 'microsoft'),
]

RULE_PREFIXES = ('domain:', 'full:', 'keyword:', 'regexp:')


def convert_upstream_line(line):
    line = line.split('#', 1)[0].strip()
    if not line or line.startswith('include:'):
        return None
    rule = line.split()[0]
    if rule.startswith(RULE_PREFIXES):
        body = rule.split(':', 1)[1]
        return rule if body else None
    return 'domain:' + rule


def read_upstream(name):
    path = os.path.join(UP, name)
    if not os.path.isfile(path):
        raise FileNotFoundError('upstream file missing: ' + name)
    with io.open(path, 'r', encoding='utf-8') as f:
        return f.read().splitlines()


def expand_upstream(name, stack=None, cache=None):
    if cache is None:
        cache = {}
    if stack is None:
        stack = []
    if name in stack:
        raise ValueError('upstream include cycle: ' + ' -> '.join(stack + [name]))
    if name in cache:
        return cache[name]
    rules = []
    for line in read_upstream(name):
        stripped = line.strip()
        if stripped.startswith('include:'):
            inc = stripped.split()[0].split(':', 1)[1]
            rules.extend(expand_upstream(inc, stack + [name], cache))
        else:
            r = convert_upstream_line(line)
            if r:
                rules.append(r)
    cache[name] = rules
    return rules


# глобальное владение: все правила, которые уже есть в любом файле data/
owned = {}
for fname in os.listdir(DATA):
    path = os.path.join(DATA, fname)
    if not os.path.isfile(path):
        continue
    with io.open(path, 'r', encoding='utf-8', newline='') as f:
        for line in f.read().splitlines():
            s = line.strip()
            if s.startswith(RULE_PREFIXES):
                owned.setdefault(s, fname)

report = []
cache = {}
for our, upstream in MAPPING:
    if not os.path.isfile(os.path.join(UP, upstream)):
        report.append((our, upstream, 'NO UPSTREAM', 0))
        continue
    ups = expand_upstream(upstream, cache=cache)
    additions = []
    for r in ups:
        if r in owned:
            continue
        owned[r] = our
        if r not in additions:
            additions.append(r)
    if not additions:
        report.append((our, upstream, 0, len(ups)))
        continue
    path = os.path.join(DATA, our)
    with io.open(path, 'r', encoding='utf-8', newline='') as f:
        text = f.read()
    text = text.rstrip('\r\n') + '\r\n\r\n'
    block = '\r\n'.join(sorted(set(additions))) + '\r\n'
    text += block
    with io.open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    report.append((our, upstream, len(set(additions)), len(ups)))

for our, upstream, added, total in report:
    print(f'{our} <- {upstream}: +{added} (апстрим: {total})')
print('merge done')
