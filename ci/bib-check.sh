#!/bin/sh
# bib-check.sh -- BibTeX reads bib/apice.bib and bib/pool.bib whole, with the style's own apalike-AMS.bst: every entry
# cited (\citation{*}): apice.bib alone, then with pool.bib (whose entries may crossref a volume in apice.bib, as the
# alignment tool reads them). Fails on any BibTeX error (warnings are allowed). Needs no APICe, no
# network, nothing outside this repository: anyone can run it from the repository's root (2026-12-04).
set -u
root=$(pwd); t=$(mktemp -d); status=0
for f in apice pool; do
  data=$f; [ "$f" = pool ] && data=apice,pool
  printf '\\citation{*}\n\\bibstyle{apalike-AMS}\n\\bibdata{%s}\n' "$data" > "$t/$f.aux"
  ( cd "$t" && BSTINPUTS="$root:" BIBINPUTS="$root/bib:" bibtex -terse "$f" > "$f.out" 2>&1 ); rc=$?
  n=$(grep -c '^@' "$root/bib/$f.bib"); e=$(grep -c 'error message' "$t/$f.out" || true)
  echo "bib/$f.bib ($data): $n entries, bibtex exit $rc, $(wc -l < "$t/$f.bbl" | tr -d ' ') lines of .bbl"
  if [ "$rc" -ge 2 ] || [ "$e" -gt 0 ]; then status=1; sed -n '1,40p' "$t/$f.out"; fi
done
rm -rf "$t"; exit $status
