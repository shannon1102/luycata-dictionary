# Luycata Dictionary

[Tiếng Việt](README.md) | English

An open English–Vietnamese dictionary for Vietnamese learners of English, developed by VanSE ([Luycata](https://luycata.lovevibee.cloud)).

It is **based on** [english-vietnamese-dictionary](https://github.com/skypediacode/english-vietnamese-dictionary) by Skypedia, itself based on the [MinhQND Dictionary](https://github.com/minhqnd/dictionary), Wiktionary and other open sources. Those authors are not involved in this project and do not endorse it. See [ATTRIBUTION.md](ATTRIBUTION.md).

**What is new:** rewritten senses and examples for common words, translated examples and usage notes for academic words, removal of duplicate senses and template examples at build time, and a source tag (`luycata` or `upstream`) on every sense. Current figures are in [stats-luycata.json](stats-luycata.json).

**Quality:** the new entries were drafted by AI, then checked by script and by sampling. People have not reviewed all of them, so expect some mistakes.

**Build** (Python 3.10+, no packages); output goes to `dist/`:

```bash
python3 scripts/luycata/check.py
python3 -m unittest discover -s tests -v
python3 scripts/luycata/build.py
```

The data formats and roadmap are in the [Vietnamese README](README.md). `dictionary_en_vi.db`, `web/` and `core/` are unmodified upstream work; the site addresses in them belong to Skypedia.

**License:** [CC BY-SA 4.0](LICENSE).
