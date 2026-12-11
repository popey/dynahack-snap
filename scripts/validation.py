"""Identity assertions must remain active with PYTHONOPTIMIZE enabled."""
import re
SOURCE = '25aaf2ab6a27a9104864d22337d7117c7d261571'

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def identity(meta, source):
    expected = {'name': 'dynahack', 'version': 'v0.6.0', 'base': 'core24',
                'grade': 'stable', 'confinement': 'strict', 'architectures': ['amd64']}
    require(all(meta.get(key) == value for key, value in expected.items()), 'Installed metadata differs from reviewed identity')
    require(source == SOURCE, 'Installed upstream revision differs from reviewed release')

def turn(screen):
    matches = re.findall(r'\bT:\s*(\d+)\b', screen)
    require(len(matches) == 1, 'Missing or ambiguous rendered turn counter')
    return int(matches[0])

def gameplay_ready(screen, minimum=None):
    if ('It is written in the Book' in screen or '--More--' in screen
            or 'Snapstead' not in screen or 'HP:' not in screen
            or not re.search(r'\bT:\s*\d+', screen)):
        return False
    return minimum is None or turn(screen) > minimum
