#!/usr/bin/env python3
"""Which decks a push touches: the CI child pipeline that builds them, and only them.

    impact.py <before-sha>            YAML for the child pipeline, on stdout
    impact.py <before-sha> --list     the decks, one per line, each with why

Run from a deck repository's root (beamer-almamater/ci/impact.gitlab-ci.yml). The rule (Andrea, 2026-11-09): a deck is
built when something it reads changed, and only then.

- deps/<deck>.files lists every file of the repository the deck reads, links and their targets in .style alike
  (decks/records.pl writes it at each build). A deck is touched when a changed file is on its list.
- A move of .style counts as the files changed between the two pins, as .style/<path>. A shared .sty that only adds
  definitions (comments aside, every other line and every existing definition unchanged) counts only for the decks
  using a new name, in their .tex or in a repository file they read (Andrea, 2026-11-10: \\umail must not rebuild
  everything). A .sty change that only adds a class option (its flag, its \\DeclareOption, its own \\if...\\fi
  block) counts only for the decks naming the option in \\documentclass; the style's version lines never count
  (2026-11-14: bbs must not rebuild everything). An added \\DeclareAcronym{x} is a definition too, used by \\ac{x},
  \\acs*{x}...; and the repository's own .sty files follow the same rule (2026-12-04: a name copied from the canon into
  sty/names.sty rebuilt every deck of 17 repos). A .bst change that only adds FUNCTIONs counts for no deck; one that only
  changes FUNCTIONs counts for the decks citing an entry of a type that calls a changed one, unless a FUNCTION run for
  every entry is touched (2026-11-27). Its bib/apice.bib is decided entry by entry: the entries whose type or text changes, appears or goes, their crossref children, and the decks citing
  them in bib/cites/<deck>.keys. Its pool.bib never counts: no deck reads it.
- A repository's own .bib (a course before the shared file) is decided the same way, entry by entry.
- .latexmkrc, .gitlab-ci.yml, .gitmodules: every deck. A deck with no deps/<deck>.files: built, whatever changed.
- deps/ and bib/cites/ are what a build writes: changing them touches nothing.
- Each deck built is checked by ../check/urls.py (its .tex and the repository's own layers it reads): a deck whose web or
  mail addresses are not in the house form gets a failing job urls:<deck> listing them (Andrea, 2026-11-10). The rule
  binds a deck when it is built anyway, never all decks at once.
- With no <before-sha> (zeros: the repository's first push, or a pipeline run by hand; impact runs on main only):
  every deck, since nothing of it has been built yet (ICCCI 2013, 2026-11-09: the parent commit as the comparison
  built nothing on a new repository's first push). A <before-sha> not in the history: the parent commit.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

EVERY = {'.latexmkrc', '.gitlab-ci.yml', '.gitmodules'}


def git(*a, cwd=None):
    r = subprocess.run(['git', *a], capture_output=True, text=True, cwd=cwd)
    return r.stdout if r.returncode == 0 else None


def names(*a, cwd=None):
    """git's changed paths as they are: -z, so a name with spaces or accents comes whole, unquoted (2026-11-15:
    'html/C1 – Visions of IoT I. Humans.html' was split at its spaces and its dash came octal-quoted)"""
    out = git(*a, '-z', cwd=cwd)
    return None if out is None else [n for n in out.split('\0') if n]


def lines(p):
    """a deps/<deck>.files list: one path per line, spaces kept"""
    return [l for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]


def decks():
    return sorted(p.stem for p in Path('tex').glob('*.tex'))


def parse(text):
    """entries: key -> (normalised text, crossref parent); strings: name -> value; preamble"""
    entries, strings, preamble, i = {}, {}, [], 0
    for m in re.finditer(r'@(\w+)\s*[{(]', text or ''):
        if m.start() < i: continue
        j, depth = m.end(), 1
        while j < len(text) and depth:
            depth += {'{': 1, '(': 1, '}': -1, ')': -1}.get(text[j], 0); j += 1
        body, kind = text[m.end():j - 1], m.group(1).lower()
        i = j
        if kind == 'string':
            name, _, value = body.partition('=')
            strings[name.strip().lower()] = re.sub(r'\s+', ' ', value).strip()
        elif kind == 'preamble':
            preamble.append(re.sub(r'\s+', ' ', body).strip())
        elif kind != 'comment':
            key = body.split(',', 1)[0].strip().lower()
            cr = re.search(r'^\s*crossref\s*=\s*[{"]([^}"]*)[}"]', body, re.M | re.I)
            # the entry type is part of the entry: @article to @incollection prints otherwise (2026-11-27, bmc-advcomp58)
            entries[key] = (kind + ' ' + re.sub(r'\s+', ' ', body).strip(), cr.group(1).strip().lower() if cr else None)
    return entries, strings, preamble


def changed_entries(old, new):
    """the keys whose entry changed, with their crossref children; None: every deck (an @preamble changed)"""
    (o, os_, op), (n, ns, np) = parse(old), parse(new)
    if op != np: return None
    ch = {k for k in o.keys() | n.keys() if o.get(k, (None,))[0] != n.get(k, (None,))[0]}
    for s in {s for s in os_.keys() | ns.keys() if os_.get(s) != ns.get(s)}:
        ch |= {k for k, (body, _) in n.items() if re.search(r'(?:=|#)\s*' + re.escape(s) + r'\s*(?=[,#}]|$)', body, re.I)}
    grew = True
    while grew:
        more = {k for k, (_, p) in n.items() if p in ch} - ch
        ch |= more; grew = bool(more)
    return ch


def citing(keys):
    out = set()
    for d in decks():
        f = Path(f'bib/cites/{d}.keys')
        if not f.exists() or keys & {k.strip().lower() for k in f.read_text().split()}: out.add(d)
    return out


DEF = re.compile(r'\\(?:(?:new|renew|provide)command\*?|DeclareRobustCommand\*?|(?:New|Renew|Provide|Declare)Document'
                 r'(?:Command|Environment)|(?:new|renew)environment\*?|g?def|(DeclareAcronym))\s*\{?\s*\\?([A-Za-z@]+)\s*\}?')
# an acronym (acro's \DeclareAcronym{id}{...}) is a definition named acro:<id>, used by \ac{id}, \acs*{id}, \Acl{id}...
# (2026-12-04: the pd line added to 17 repos' sty/names.sty rebuilt every deck of each)


def definitions(text):
    """(name -> its whole definition, normalised), and the rest of the text, normalised; comments out"""
    text = '\n'.join(re.sub(r'(?<!\\)%.*', '', l) for l in text.split('\n'))
    defs, rest, i = {}, [], 0
    for m in DEF.finditer(text):
        if m.start() < i: continue
        j = m.end()
        while True:                          # parameters, optional and mandatory arguments
            k = j
            while k < len(text) and text[k] in ' \t\n': k += 1
            if k < len(text) and text[k] in '[{':
                close, depth = {'[': ']', '{': '}'}[text[k]], 0
                for e in range(k, len(text)):
                    depth += {'{': 1, '[': 1, '}': -1, ']': -1}.get(text[e], 0)
                    if depth == 0 and text[e] == close: break
                j = e + 1
            elif k < len(text) and text[k] == '#': j = k + 2
            else: break
        name = ('acro:' if m.group(1) else '') + m.group(2)
        rest.append(text[i:m.start()]); defs.setdefault(name, '')
        defs[name] += ' '.join(text[m.start():j].split())
        i = j
    rest.append(text[i:])
    return defs, ' '.join(''.join(rest).split())


VERSION = re.compile(r'^\\newcommand\{\\style(?:major|minor|patch)\}\{[^}]*\}[ \t]*$', re.M)


def unversioned(text):
    """the text without the style's version lines: a release number changes no deck's page (2026-11-14)"""
    return VERSION.sub('', text or '')


def option_additions(old, new):
    """the class options a .sty change only adds (2026-11-14, bbs): every existing line kept, each inserted run of lines
    either declaring a new option or a new flag, setting or reading one, or a whole \\if<new flag>...\\fi block.
    None: the change does more."""
    strip = lambda t: [l.strip() for l in (re.sub(r'(?<!\\)%.*', '', x) for x in unversioned(t).split('\n')) if l.strip()]
    a, b = strip(old), strip(new)
    opts = set(re.findall(r'\\DeclareOption\{([^}]+)\}', '\n'.join(b))) - set(re.findall(r'\\DeclareOption\{([^}]+)\}', '\n'.join(a)))
    flags = set(re.findall(r'\\newif\\if(\S+)', '\n'.join(b))) - set(re.findall(r'\\newif\\if(\S+)', '\n'.join(a)))
    if not opts or not flags: return None
    mine = re.compile(r'\\DeclareOption\{(?:%s)\}|\\(?:newif\\if|if)(?:%s)(?![A-Za-z@])|\\(?:%s)(?:true|false)(?![A-Za-z@])'
                      % ('|'.join(map(re.escape, opts)), '|'.join(map(re.escape, flags)), '|'.join(map(re.escape, flags))))
    iff = re.compile(r'\\if(?:%s)(?![A-Za-z@])' % '|'.join(map(re.escape, flags)))
    kept, k = [], 0
    while k < len(b):                        # the new file less what the options add: it must be the old file
        if iff.match(b[k]):                  # a whole \\if<new flag>...\\fi block, nested \\if counted
            depth = 0
            while k < len(b):
                depth += len(re.findall(r'\\if[A-Za-z@]*', b[k])) - len(re.findall(r'\\fi(?![A-Za-z@])', b[k]))
                k += 1
                if depth <= 0: break
            continue
        if not mine.search(b[k]): kept.append(b[k])
        k += 1
    if kept != a: return None
    return opts


def using_option(opts):
    """the decks whose \\documentclass options name one of the options"""
    out = set()
    for d in decks():
        m = re.search(r'^[^%\n]*\\documentclass\[([^\]]*)\]', Path(f'tex/{d}.tex').read_text(errors='replace'), re.M)
        if m and set(o.strip() for o in m.group(1).split(',')) & opts: out.add(d)
    return out


def additions(old, new):
    """the names a .sty change only adds; None: the change does more (a redefinition, any other line)"""
    (od, orest), (nd, nrest) = definitions(old), definitions(new)
    if orest != nrest or any(nd.get(k) != v for k, v in od.items()): return None
    return set(nd) - set(od)


BSTCMD = re.compile(r'^(FUNCTION|MACRO|ENTRY|INTEGERS|STRINGS|READ|EXECUTE|ITERATE|REVERSE|SORT)\b', re.M)


def bst_blocks(text):
    """the .bst as [(command, name, its whole text normalised)], comments out: a FUNCTION is named by its first argument"""
    text = '\n'.join(re.sub(r'(?<!\\)%.*', '', l) for l in text.split('\n'))
    starts = [m.start() for m in BSTCMD.finditer(text)] + [len(text)]
    out = []
    for a, b in zip(starts, starts[1:]):
        block = text[a:b]; cmd = block.split(None, 1)[0]
        m = re.match(r'\w+\s*\{\s*([^}\s]*)\s*\}', block)
        out.append((cmd, m.group(1) if m and cmd in ('FUNCTION', 'MACRO') else '', ' '.join(block.split())))
    return out


def bst_additions(old, new):
    """the FUNCTIONs a .bst change only adds; None: the change does more. Taking the new FUNCTIONs out of the new text
    must give back the old one, block for block: then every entry type that existed prints as before (2026-11-10)"""
    o, n = bst_blocks(old), bst_blocks(new)
    known = {(c, k) for c, k, _ in o}
    added = {k for c, k, _ in n if c == 'FUNCTION' and (c, k) not in known}
    return added if [b for b in n if not (b[0] == 'FUNCTION' and b[1] in added)] == o else None


def bst_changed_types(old, new):
    """the entry types a .bst change can print differently, as (types, functions); None: it may touch every entry.
    Only FUNCTIONs changed (every other block the same, no FUNCTION added or gone): a FUNCTION is touched when it
    changed or calls a touched one (a 'name is a call too, call.type$ calls every FUNCTION); if one run for every
    entry or for the whole list (EXECUTE, ITERATE, REVERSE, but call.type$) is touched, None; else the touched
    FUNCTIONs are the entry types that print otherwise, default.type standing for the types with no FUNCTION of their
    own (2026-11-27: institution after a thesis's school must not rebuild every deck)"""
    o, n = bst_blocks(old), bst_blocks(new)
    if [b for b in o if b[0] != 'FUNCTION'] != [b for b in n if b[0] != 'FUNCTION']: return None
    of = {k.lower(): t for c, k, t in o if c == 'FUNCTION'}
    nf = {k.lower(): t for c, k, t in n if c == 'FUNCTION'}
    if of.keys() != nf.keys(): return None
    calls = {}
    for k, t in nf.items():
        body = re.sub(r'"[^"]*"', ' ', re.sub(r'^\w+\s*\{[^}]*\}', '', t))
        toks = {x.lower() for x in re.findall(r"'?([^\s{}']+)", body)}
        calls[k] = set(nf) if 'call.type$' in toks else toks & nf.keys()
    hit = {k for k in nf if of[k] != nf[k]}
    grew = True
    while grew:
        more = {k for k, c in calls.items() if c & hit} - hit
        hit |= more; grew = bool(more)
    roots = set()
    for c, _, t in n:
        if c in ('EXECUTE', 'ITERATE', 'REVERSE'):
            roots |= {x.lower() for x in re.findall(r'\{\s*([^}\s]+)\s*\}', t)} - {'call.type$'}
    if roots & hit: return None
    return hit, set(nf)


def citing_types(types, functions, bibs):
    """the decks citing an entry (or its crossref parent) of one of the types; a key of no known type, or a deck with no
    bib/cites/<deck>.keys: built. bibs: the texts the decks read, apice.bib first"""
    kind, parent = {}, {}
    for text in bibs:
        for m in re.finditer(r'@(\w+)\s*[{(]\s*([^,\s]+)\s*,', text or ''):
            kind.setdefault(m.group(2).lower(), m.group(1).lower())
        for k, (_, p) in parse(text)[0].items():
            parent.setdefault(k, p)
    def touches(k):
        t = kind.get(k)
        return t is None or t in types or (t not in functions and 'default.type' in types)
    out = set()
    for d in decks():
        f = Path(f'bib/cites/{d}.keys')
        if not f.exists(): out.add(d); continue
        keys = {k.strip().lower() for k in f.read_text().split()}
        keys |= {parent[k] for k in keys if parent.get(k)}
        if any(touches(k) for k in keys): out.add(d)
    return out


def own_bibs():
    """the repository's own .bib files, links into .style and pool.bib aside"""
    return [p.read_text(encoding='utf-8', errors='replace') for p in sorted(Path('bib').glob('*.bib'))
            if not p.is_symlink() and p.name != 'pool.bib']


def using(names):
    """the decks whose .tex, or a repository file they read, uses one of the names (a command, or an environment)"""
    if not names: return set()
    cmds = [n for n in names if not n.startswith('acro:')]; acros = [n[5:] for n in names if n.startswith('acro:')]
    alts = []
    if cmds: alts += [r'\\(?:' + '|'.join(map(re.escape, cmds)) + r')(?![A-Za-z@])',
                      r'\\begin\{(?:' + '|'.join(map(re.escape, cmds)) + r')\}']
    if acros: alts += [r'\\[Aa]c[a-z]*\*?\s*(?:\[[^\]]*\])?\s*\{(?:' + '|'.join(map(re.escape, acros)) + r')\}']
    pat = re.compile('|'.join(alts))
    seen, out = {}, set()
    def uses(f):
        if f not in seen:
            p = Path(f)
            own = p.is_file() and not p.is_symlink() and not f.startswith('.style/')   # links lead into .style
            seen[f] = bool(own and pat.search(p.read_text(errors='replace')))
        return seen[f]
    for d in decks():
        deps = Path(f'deps/{d}.files')
        read = [f'tex/{d}.tex'] + (lines(deps) if deps.exists() else [])
        if not deps.exists() or any(uses(f) for f in read): out.add(d)
    return out


def style_files(old_pin, new_pin):
    """the files changed between two pins of .style, as .style/<path>, the two texts of bib/apice.bib when it changed,
    the .sty and .bst texts, and apice.bib as the new pin has it"""
    url = git('config', '-f', '.gitmodules', 'submodule..style.url').strip()
    if url.startswith('../'):
        import os
        host, ns = os.environ.get('CI_SERVER_HOST'), os.environ.get('CI_PROJECT_NAMESPACE')
        tok = os.environ.get('CI_JOB_TOKEN')
        if host and tok: url = f'https://gitlab-ci-token:{tok}@{host}/{ns}/{url[3:]}'
        else:                                  # on a desk: the sibling clone, with or without .git
            p = (Path.cwd() / url).resolve()
            url = str(p if p.exists() else p.with_suffix(''))
    with tempfile.TemporaryDirectory() as d:
        if git('clone', '-q', '--filter=blob:none', '--no-checkout', url, d) is None:
            return None, None, None, None, None
        ns = names('diff', '--name-only', old_pin, new_pin, cwd=d)
        if ns is None: return None, None, None, None, None
        files = {'.style/' + n for n in ns}
        bib = '.style/bib/apice.bib'
        old = git('show', f'{old_pin}:bib/apice.bib', cwd=d) if bib in files else None
        new = git('show', f'{new_pin}:bib/apice.bib', cwd=d) if bib in files else None
        sty = {f: (git('show', f'{old_pin}:{f[7:]}', cwd=d) or '', git('show', f'{new_pin}:{f[7:]}', cwd=d) or '')
               for f in files if f.endswith(('.sty', '.bst'))}
        now = new if new is not None else git('show', f'{new_pin}:bib/apice.bib', cwd=d)
        return files, old, new, sty, now


def touched(before):
    if not before: return {d: 'first push or a pipeline run by hand: nothing built yet' for d in decks()}
    base = before if before and git('cat-file', '-e', before + '^{commit}') is not None else 'HEAD~1'
    ns = names('diff', '--name-only', base, 'HEAD')
    if ns is None: return {d: 'no history to compare with' for d in decks()}
    changed = set(ns)
    out = {}
    def mark(ds, why):
        for d in ds: out.setdefault(d, why)
    if changed & EVERY:
        mark(decks(), 'changed: ' + ', '.join(sorted(changed & EVERY))); return out
    # .style moved: its changed files, apice.bib entry by entry
    if '.style' in changed:
        old_pin = (git('ls-tree', base, '.style') or '').split()
        new_pin = (git('ls-tree', 'HEAD', '.style') or '').split()
        files, old, new, sty, now = style_files(old_pin[2], new_pin[2]) if len(old_pin) > 2 and len(new_pin) > 2 else (None,) * 5
        if files is None:
            mark(decks(), '.style moved, its changes unreadable'); return out
        for f, (a, b) in sty.items():
            if f.endswith('.bst'):              # new entry types only: no deck prints otherwise; the decks citing an
                if bst_additions(a, b) is not None: files.discard(f); continue   # entry of a new type: apice.bib's
                tf = bst_changed_types(a, b)    # changed FUNCTIONs: the decks citing an entry of a type they print
                if tf is not None:
                    files.discard(f)
                    mark(citing_types(*tf, [now] + own_bibs()), f'{f} prints otherwise: ' + ', '.join(sorted(tf[0])))
                continue
            added = additions(unversioned(a), unversioned(b))
            if added is None:
                opts = option_additions(a, b)
                if opts is None: continue
                files.discard(f)
                mark(using_option(opts), f'{f} adds the option(s) ' + ', '.join(sorted(opts)))
                continue
            files.discard(f)
            mark(using(added), f'{f} adds ' + ', '.join(sorted(added)))
        changed |= files
        if old is not None or new is not None:
            ch = changed_entries(old, new)
            if ch is None: mark(decks(), 'apice.bib: @preamble changed')
            else: mark(citing(ch), 'cites an entry changed in apice.bib: ' + ', '.join(sorted(ch))[:200])
    # the repository's own .bib files (not links into .style): entry by entry
    for b in sorted(c for c in changed if re.fullmatch(r'bib/[^/]+\.bib', c) and not Path(c).name == 'pool.bib'):
        if Path(b).is_symlink(): continue
        ch = changed_entries(git('show', f'{base}:{b}'), Path(b).read_text(encoding='utf-8') if Path(b).exists() else '')
        if ch is None: mark(decks(), f'{b}: @preamble changed')
        else: mark(citing(ch), f'cites an entry changed in {b}')
    # every other file: the decks that read it; a repository .sty that only adds definitions (sty/names.sty gaining a
    # name copied from the canon) counts only for the decks using a new name, as a shared .sty does (2026-12-04)
    files = {c for c in changed if not c.endswith('.bib') and not c.startswith(('deps/', 'bib/cites/')) and c != '.style'}
    for f in sorted(c for c in files if c.endswith('.sty') and not c.startswith('.style/')):
        if Path(f).is_symlink() or not Path(f).exists(): continue
        added = additions(git('show', f'{base}:{f}') or '', Path(f).read_text(encoding='utf-8'))
        if added is None: continue
        files.discard(f)
        if added: mark(using(added), f'{f} adds ' + ', '.join(sorted(added)))
    for d in decks():
        f = Path(f'deps/{d}.files')
        if not f.exists():
            if files or changed - {c for c in changed if c.startswith(('deps/', 'bib/cites/'))}:
                mark([d], 'no deps/%s.files' % d)
            continue
        hit = files & set(lines(f))
        if hit: mark([d], 'reads ' + ', '.join(sorted(hit))[:200])
    return out


def urlcheck(d):
    """the hits of ../check/urls.py on a deck's .tex and the repository's own layers it reads; '' if none"""
    import os
    urls = Path(__file__).resolve().parent.parent / 'check' / 'urls.py'
    if not urls.exists(): return ''
    deps = Path(f'deps/{d}.files')
    files = [f'tex/{d}.tex'] + [f for f in (lines(deps) if deps.exists() else [])
                                 if f.endswith(('.sty', '.tex')) and not f.startswith('.style/')
                                 and Path(f).is_file() and not Path(f).is_symlink() and f != f'tex/{d}.tex']
    r = subprocess.run([sys.executable, str(urls), *files], capture_output=True, text=True)
    return '' if r.returncode == 0 else r.stdout


def deck_template():
    lines = Path('.gitlab-ci.yml').read_text().splitlines()
    i = lines.index('.deck:')
    j = next((k for k in range(i + 1, len(lines)) if lines[k] and not lines[k].startswith(' ')), len(lines))
    return '\n'.join(lines[i:j]).rstrip()


def main(argv):
    if not argv: sys.exit(__doc__)
    before = '' if re.fullmatch(r'0*', argv[0]) else argv[0]
    t = touched(before)
    if '--list' in argv:
        for d in sorted(t): print(f'{d}\t{t[d]}')
        return
    print('# generated by beamer-almamater/ci/impact.py: the decks this push touches')
    for d in sorted(t): print(f'#   {d}: {t[d]}')
    print(deck_template()); print()
    if not t:
        print('no-deck-touched:\n  image: alpine:latest\n  script:\n    - echo "no deck reads a changed file"')
    for d in sorted(t):
        print(f'{d}:\n  extends: .deck\n  variables:\n    DECK: {d}\n')
        hits = urlcheck(d)
        if hits:
            lines = [l for l in hits.splitlines() if l.strip()]
            print(f'urls:{d}:\n  image: alpine:latest\n  script:')
            for l in lines: print('    - ' + __import__('json').dumps('echo ' + __import__('shlex').quote(l)))
            print('    - exit 1\n')


if __name__ == '__main__':
    main(sys.argv[1:])
