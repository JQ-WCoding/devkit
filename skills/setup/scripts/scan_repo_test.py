"""scan_repo.py tests on throwaway repos in several stacks: the fingerprint fills Layout, Code style, internal modules,
path shapes, DB traces and runtime facts without language or framework names in the script.
Usage: python3 -I skills/setup/scripts/scan_repo_test.py
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'scan_repo.py')
PY = sys.executable
FAILS = []


def check(name, cond, out=''):
    print(('ok    ' if cond else 'FAIL  ') + name)
    if not cond:
        FAILS.append(name)
        print('      ' + str(out).replace('\n', '\n      ')[:2500])


def make(files, git=True):
    r = tempfile.mkdtemp(prefix='scan-')
    for rel, text in files.items():
        p = os.path.join(r, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
    if git:
        subprocess.run(['git', '-C', r, 'init', '-q'], check=True)
    return r


def run(r):
    p = subprocess.run([PY, '-I', SCRIPT, r], capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout + p.stderr


def section(out, title):
    m = re.search(r'^## ' + re.escape(title) + r'.*?(?=^## |\Z)', out, re.M | re.S)
    return m.group(0) if m else ''


SWIFT = {
    'Package.swift': '// swift-tools-version:5.9\n',
    'Sources/Kit/OrderStore.swift': 'final class OrderStore {\n    func load() {}\n}\n',
    'Sources/Kit/OrderView.swift': 'struct OrderView {\n    let store = OrderStore()\n    func go() { store.load() }\n}\n',
    'Sources/Kit/ListView.swift': 'struct ListView {\n    let s = OrderStore()\n    let url = "/api/orders/list"\n}\n',
}
DOTNET = {
    'App.csproj': '<Project Sdk="x"></Project>\n',
    'Services/OrderService.cs': 'public class OrderService { public void Find() {} }\n',
    'Controllers/OrderController.cs': 'class OrderController {\n    OrderService orderService;\n'
                                      '    [Route("/api/orders/detail")] void A() { orderService.Find(); }\n}\n',
    'Controllers/ShipController.cs': 'class ShipController {\n    OrderService orderService;\n    void B() { orderService.Find(); }\n}\n',
    'appsettings.json': '{\n  "Port": 5000,\n  "Db": "postgresql://db:5432/app"\n}\n',
    'appsettings.Development.json': '{\n  "Port": 5001\n}\n',
    'db/migrations/001_init.sql': 'create table orders (id int);\n',
    'config/app.yml': 'password: hunter2xyz\n',
}


def test_swift():
    code, out = run(make(SWIFT))
    check('Swift: Layout shows Package.swift', code == 0 and 'Package.swift' in section(out, 'Layout'), out)
    check('Swift: Code style has .swift', '`.swift`' in section(out, 'Code style'), section(out, 'Code style'))
    s1 = section(out, 'Most-used internal modules')
    check('Swift: OrderStore is a most-referenced internal module', 'OrderStore' in s1, s1)
    check('Swift: path literal /api/orders/list in path shapes', '/api/orders/list' in section(out, 'Path shapes'), out)


def test_dotnet():
    code, out = run(make(DOTNET))
    check('.NET: Layout shows App.csproj', code == 0 and 'App.csproj' in section(out, 'Layout'), out)
    s1 = section(out, 'Most-used internal modules')
    check('.NET: OrderService referenced and called', 'OrderService' in s1 and 'orderService.Find' in s1, s1)
    check('.NET: annotation path literal in path shapes', '/api/orders/detail' in section(out, 'Path shapes'), out)
    db = section(out, 'DB traces')
    check('.NET: DB traces show SQL, migration folder and URL scheme', 'SQL files 1' in db and 'db/migrations' in db
          and 'postgresql' in db, db)
    env = section(out, 'Runtime environment')
    check('.NET: port and profile from config files', '5000' in env and 'Development' in env, env)
    check('.NET: secret location shown, value never', 'config/app.yml:1' in env and 'hunter2xyz' not in out, env)


def test_python_without_manifest():
    files = {'app.py': 'from lib import helper\nhelper.run()\n', 'lib/helper.py': 'def run(): pass\n',
             'jobs/nightly.py': 'from lib import helper\nhelper.run()\n', 'tests/test_app.py': 'import app\n'}
    code, out = run(make(files))
    check('Python: Layout lists tests/', code == 0 and 'tests/' in section(out, 'Layout'), out)
    check('Python: helper is a most-referenced module', 'helper' in section(out, 'Most-used internal modules'), out)


def test_gitignore_without_git():
    files = {'.gitignore': 'deps/\n', 'deps/lib/x.js': 'x\n', 'src/a.js': 'let a = 1\n'}
    code, out = run(make(files, git=False))
    check('No git: root .gitignore folders are skipped', code == 0 and 'deps' not in section(out, 'Layout')
          and 'src/' in section(out, 'Layout'), out)


def test_no_language_names():
    with open(SCRIPT, encoding='utf-8') as f:
        src = f.read().replace('scan_repo.py', '')
    names = re.findall(r'(?i)package\.json|pom\.xml|gradle|maven|cargo|go\.mod|pyproject|gemfile|composer|csproj|'
                       r'spring|mybatis|hibernate|django|prisma|jdbc|react|vue|angular|nestjs|express|lombok|'
                       r'\.java\b|\.kt\b|\.tsx?\b|\.jsx?\b|\.py\b|\.rb\b|\.php\b|\.cs\b|\.go\b|\.rs\b|'
                       r'node_modules|venv|nvmrc|python-version|ruby-version', src)
    check('No language, framework or tool names in scan_repo.py', not names, sorted(set(n.lower() for n in names)))


for fn in [v for k, v in sorted(globals().items()) if k.startswith('test_')]:
    fn()
if FAILS:
    print(f'\n{len(FAILS)} failed')
    sys.exit(1)
print('\nall scan_repo tests passed')
