# Contributing

Thanks for helping creators ship better videos!

## Ground rules

1. **Compliance first.** Features must work on the creator's own local
   files. No scraping, downloading, engagement automation, or
   misleading-metadata generation will be accepted. See
   [docs/COMPLIANCE.md](docs/COMPLIANCE.md).
2. **Zero runtime dependencies.** The standard library only, so anyone can
   run the tool anywhere Python runs.
3. **Cite platform rules.** If a check encodes a YouTube rule, link the
   official help page in `docs/COMPLIANCE.md`.

## Development

```bash
git clone https://github.com/qunzengtools/upload-preflight.git
cd upload-preflight
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

- Add a test for every new check or fix.
- Keep messages actionable: say what is wrong *and* how to fix it.
- Warnings are for judgement calls; errors are for things that will
  definitely break or violate a documented rule.
