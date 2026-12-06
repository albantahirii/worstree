# Dictionaries

| File | Words | Source | License |
|------|-------|--------|---------|
| `english_web2.txt` | 235,976 lines (234,456 unique after lower-casing) | Webster's Second International Dictionary (1934), as distributed in `/usr/share/dict/web2` on BSD/macOS | Public domain (copyright lapsed, per the file's original README) |
| `english_50k.txt` (default) | 50,000 | Uniform random sample (seed 2026) of the 234,456 normalised words of `english_web2.txt`, sorted. No words or prefixes were chosen by hand. | Public domain (derived from `english_web2.txt`) |
| `albanian_sample.txt` | 120 | Hand-curated by the Worstree authors | Same as the project |

Neither file carries usage frequencies, so all frequencies start at 0 and are learned from real selections (spec S07-R1).

`english_50k.txt` can be regenerated exactly (the result is byte-identical):

```bash
.venv/bin/python -c "import random, pathlib; from worstree.core import Trie; from worstree.io.loader import load_dictionary; t = Trie(None); load_dictionary(pathlib.Path('data/dictionaries/english_web2.txt'), t); w = sorted(random.Random(2026).sample(t.complete(''), 50_000)); open('data/dictionaries/english_50k.txt', 'w', encoding='utf-8').write('\\n'.join(w) + '\\n')"
```

Format (spec S05-R1): one `word` or `word<TAB>frequency` per line; `#` starts a comment.
