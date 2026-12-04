# One bibliography for every deck

Since 2026-11-09 every deck, course or talk, reads one shared bibliography, `apice.bib`, kept here and reached through
the pinned `.style` submodule like the theme (Andrea's design, 2026-11-09).

| file | what |
| --- | --- |
| `apice.bib` | every entry a deck cites: an APICe record's BibTeX, minus the abstract, under our key; or a web resource as `@webpage` |
| `pool.bib` | the reserve: entries of the old `.bib` files that no deck cites; no deck reads it |

## In a deck repository

`bib/apice.bib` and `bib/pool.bib` are committed links to `../.style/bib/`, as the theme is in `sty/`; every deck says
`\bibliography{apice}` and nothing else. `bib/cites/<deck>.keys` (the keys it cites) and `deps/<deck>.files` (every
file it reads) are written at each build by `decks/records.pl` and committed.

- **A change rebuilds only the decks it touches.** When `.style` moves, the CI (`ci/impact.py`) takes the entries of
  `apice.bib` whose text changed, appeared or went, with their crossref children, and builds only the decks citing
  one. A change to `pool.bib` builds nothing.
- **The zip carries the deck's own `<deck>.bib`**: the entries it cites, their crossref parents and the `@string`s
  they use (`zip/zip.sh`), never the shared file whole.

## The rules

- **APICe gives the content**: an entry is its record's BibTeX (Publication, Talk, Thesis or, since 2026-11-10, Courseproject: a
  completed project, entry type `@courseproject`; since 2026-11-11 Coursedeck, `@coursedeck`, named `<Course>.<Label>`),
  minus the abstract,
  with an `apice` field naming the record. Where a deck's text was better, APICe was corrected first (2026-11-09:
  capitals protected, compound surnames written `{Van Hentenryck}, Pascal`, missing cities and pages).
- **The key is ours**: one entry per record, so one key per record. A record cited under several keys took the key
  most decks used; keys are unique ignoring case, as BibTeX reads them.
- **Only `published` publications.** A rejected paper is never cited (FOCLASA 2008 gave way to SAC 2009).
- **Web resources are `@webpage`**: title and URL at least; an organisation as author when there is none. They have
  no record, and are the noted exceptions to the rule above.
- **No `@string` and no `@` outside entries** in `apice.bib`.
- **A field the `.bst` cannot print beside another keeps a leading underscore** (Andrea, 2026-11-10): `_editor` for an
  editor beside an author in a `@book`/`@inbook`, `_number` for a number beside a volume in a book or proceedings
  paper. BibTeX ignores it, so the page is what it was and the warning goes; the record keeps the field. The
  alignment tool applies it whenever it writes an entry, and compares with it.
- **What the `.bst` must not lowercase is braced in the title** (Andrea, 2026-11-10), on the record first: a word with
  a capital after its first letter whole (`{BDI}`, `{tuProlog}`, `{E'GV}`, `{4.3BSD}`, `{SWARM-BOTS}`), a single
  capital but the article A (`{I}, {R}obot`), a name on its first letter, as the house writes it (`{S}tanford`,
  `{A}urora`, `{P}rolog`), the capitals of a title not in English as its language has them. Ordinary words joined
  in camel case are no name (MultiAgent). The alignment tool's integrity check fails on the capitals; the names, which look like
  ordinary words, are read by a person. Uniform rendering is the point: never stop the `.bst` lowercasing instead.

## Alignment: by need, entry by entry

`apice.bib` is aligned with APICe **piecemeal**: when an entry changes, when a deck starts citing a work, when a deck is
created or recovered; only the entries involved are touched. Never a sweep of the whole file (Andrea, 2026-11-09:
"we go PIECEMEAL ... BY NEED. Otherwise we are just dead").

The alignment is Andrea's maintenance work, done with a tool of his own that is not part of this repository (it
reads the APICe records, which need an APICe account): it writes `apice.bib` and `pool.bib`, never APICe, and an
improvement found in a deck is made on the record first, then pulled. **It is never run from CI, a hook, a schedule or
any other automation.** Using the style, its bibliography and the decks needs neither APICe nor that tool: anyone can
propose a change to these files as a merge request.

A change here is one commit; it reaches a deck repository when its `.style` moves, and rebuilds there only the decks
citing a changed entry.
