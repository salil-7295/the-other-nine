# Contributing

Bug reports and questions are welcome: [open an issue](https://github.com/salil-7295/the-other-nine/issues). For a moment on the page that looks wrong, the match id and the match clock are enough.

To change the code:

```bash
git clone https://github.com/salil-7295/the-other-nine && cd the-other-nine
pip install -e ".[dev,quality,kloppy]"
make quality      # lint, types, tests with coverage: what GitHub runs on every push
```

Three rules:

1. Every change comes with a test that fails without it. The tests need no download.
2. `othernine check` must still give the numbers in [docs/results.json](docs/results.json). If a number changes on purpose, run `make check` and say why in the [changelog](CHANGELOG.md).
3. [docs/analysis-plan.md](docs/analysis-plan.md) was written before the test and is never edited. A new idea tested later is reported as "run later, not in the plan".

A release: raise `__version__`, add its part to the changelog, then start the `release` workflow on GitHub. It runs every test, builds the package, tests the built package again, and only uploads when "publish" is ticked.
