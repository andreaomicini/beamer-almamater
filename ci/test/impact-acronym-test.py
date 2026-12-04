"""The CI's check of impact.py's acronym rule (2026-12-04, job impact-test): a \\DeclareAcronym added to a .sty, shared or
the repository's own (sty/names.sty gaining a name copied from the canon), is an addition named acro:<id>, and counts only
for the decks using it through acro's commands (\\ac, \\acs*, \\Acl, \\acf...); a changed acronym is no addition.
Run from the repository root: python3 ci/test/impact-acronym-test.py"""
import os, sys, pathlib, tempfile
src = pathlib.Path('ci/impact.py').read_text()
ns = {}; exec(compile(src.split('\nif __name__')[0], 'impact', 'exec'), ns)
add, using = ns['additions'], ns['using']
OLD = r'''\RequirePackage{acro}
\DeclareAcronym{aea}{short = {\textsf{A\&A}}, long = {\textsf{A}gents \textsf{\&} \textsf{A}rtefacts}, pdfstring = {AeA}}  % decided
\newcommand{\aea}{\acs*{aea}}
'''
PD = r'\DeclareAcronym{pd}{short = {P\&D}, long = {parallel \& distributed}, pdfstring = {PD}}  % added' + '\n'
cases = [('an acronym added is an addition', add(OLD, OLD + PD) == {'acro:pd'}),
         ('an acronym and a command added', add(OLD, OLD + PD + r'\newcommand{\pdx}{x}' + '\n') == {'acro:pd', 'pdx'}),
         ('an acronym changed is not additive', add(OLD, OLD.replace('pdfstring = {AeA}', 'pdfstring = {A&A}')) is None),
         ('a comment only is no change', add(OLD, OLD.replace('% decided', '% decided again')) == set())]
here = os.getcwd()
with tempfile.TemporaryDirectory() as d:
    os.chdir(d); os.makedirs('tex'); os.makedirs('deps')
    for deck, body in (('a', r'parallel and distributed systems (\acs{pd})'), ('b', r'the \Acf*{pd} view'),
                       ('c', r'nothing of it, \pd{} is not acro'), ('e', r'the \acs{pdx} acronym is another one')):
        pathlib.Path(f'tex/{deck}.tex').write_text('\\begin{document}' + body + '\\end{document}\n')
        pathlib.Path(f'deps/{deck}.files').write_text(f'tex/{deck}.tex\nsty/names.sty\n')
    hit = using({'acro:pd'})
    os.chdir(here)
cases += [('only the decks using the acronym', hit == {'a', 'b'})]
for name, ok in cases: print('ok  ' if ok else 'FAIL', name)
print('impact-acronym-test: %d cases' % len(cases))
sys.exit(0 if all(ok for _, ok in cases) else 1)
