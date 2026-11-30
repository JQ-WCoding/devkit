"""discover.py tests on throwaway repos: language-neutral evidence (file list, CI command lines, shell blocks in docs,
script folders) and no language or tool names in the script itself.
Usage: python3 -I skills/check/scripts/discover_test.py
"""
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'discover.py')
PY = sys.executable
FAILS = []


def check(name, cond, out=''):
    print(('ok    ' if cond else 'FAIL  ') + name)
    if not cond:
        FAILS.append(name)
        print('      ' + str(out).replace('\n', '\n      ')[:1500])


def make(files, git=True):
    r = tempfile.mkdtemp(prefix='disc-')
    for rel, text in files.items():
        p = os.path.join(r, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
    if git:
        subprocess.run(['git', '-C', r, 'init', '-q'], check=True)
    return r


def run(r):
    p = subprocess.run([PY, '-I', SCRIPT, r], capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout + p.stderr


def test_swift_package():
    code, out = run(make({'Package.swift': '// swift-tools-version:5.9\n', 'Sources/Kit/a.swift': 'let a = 1\n',
                          'Tests/KitTests/aTests.swift': 'import XCTest\n'}))
    check('Swift package: Package.swift and Tests/ are listed', code == 0 and 'Package.swift' in out
          and '`Tests/` (1 files): `KitTests/` (1)' in out, out)


def test_python_tests_only():
    code, out = run(make({'app.py': 'x = 1\n', 'tests/test_app.py': 'def test(): pass\n'}))
    check('Python without a manifest: tests/ is listed', code == 0 and '`tests/` (1 files): `test_app.py`' in out, out)


def test_ci_lines_unfiltered():
    wf = ('on: push\njobs:\n  t:\n    steps:\n      - run: |\n          for t in $(git ls-files "*_test.py"); do\n'
          '            python3 -I "$t" || exit 1\n          done\n      - run: ./tools/verify.sh\n')
    code, out = run(make({'.github/workflows/test.yml': wf}))
    check('CI: every run line is kept, with no keyword filter', code == 0 and 'python3 -I "$t" || exit 1' in out
          and './tools/verify.sh' in out, out)


def test_other_ci_layout():
    code, out = run(make({'ci/pipeline.yml': 'steps:\n  - script:\n      - dotnet test Kit.sln\n',
                          'Jenkinsfile': "pipeline { stages { stage('t') { steps { sh './gradlew check' } } } }\n"}))
    check('CI outside .github: script lists and Jenkins sh steps', code == 0 and 'dotnet test Kit.sln' in out
          and './gradlew check' in out, out)


def test_doc_shell_blocks():
    readme = '# Kit\n\n```bash\nswift test --parallel\n```\n\n```json\n{"not": "a command"}\n```\n'
    code, out = run(make({'README.md': readme, 'docs/dev.md': '```sh\nmix test\n```\n'}))
    check('Docs: shell blocks are listed, other blocks are not', code == 0 and 'swift test --parallel' in out
          and 'mix test' in out and '"not": "a command"' not in out, out)


def test_output_is_capped():
    files = {f'.github/workflows/w{i}.yml': 'steps:\n' + ''.join(f'  - run: step{i}-{j}\n' for j in range(30)) for i in range(20)}
    files.update({f'pkg{i}/README.md': '```sh\n' + ''.join(f'cmd{i}-{j}\n' for j in range(30)) + '```\n' for i in range(20)})
    code, out = run(make(files))
    check('Large repos: CI and doc lines are capped and the rest named', code == 0 and len(out) < 20000
          and 'not shown' in out, len(out))


def test_scripts_folder():
    code, out = run(make({'scripts/lint.sh': 'echo\n', 'bin/check': 'echo\n'}))
    check('Script folders are listed', code == 0 and '- `scripts/lint.sh`' in out and '- `bin/check`' in out, out)


def test_gitignored_skipped():
    code, out = run(make({'.gitignore': 'gen/\n', 'gen/huge.txt': 'x\n', 'src/a.txt': 'x\n'}))
    check('Git-ignored folders are not listed', code == 0 and '`gen/`' not in out and '`src/` (1 files): `a.txt`' in out, out)


def test_no_git():
    code, out = run(make({'Makefile': 'test:\n\techo\n'}, git=False))
    check('Works outside a git repository', code == 0 and 'Makefile' in out, out)


def test_no_language_names():
    with open(SCRIPT, encoding='utf-8') as f:
        src = f.read()
    names = re.findall(r'package\.json|pom\.xml|build\.gradle|Cargo\.toml|go\.mod|pyproject|setup\.cfg|'
                       r'Package\.swift|csproj|Gemfile|composer\.json|\bnpm\b|\bpnpm\b|\byarn\b|gradlew|mvnw|\bcargo\b|pytest', src)
    check('No language, package-manager or build-tool names in discover.py', not names, sorted(set(names)))


for fn in [v for k, v in sorted(globals().items()) if k.startswith('test_')]:
    fn()
if FAILS:
    print(f'\n{len(FAILS)} failed')
    sys.exit(1)
print('\nall discover tests passed')
