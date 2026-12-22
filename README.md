# Russian form trainer

A WaniKani-style trainer for Russian: conjugation, declension, stress (ЕГЭ-style tap), dictionary forms, aspect pairs, vocabulary, chapter review, and "complete the sentence" with sentences from the classics.

**Live:** https://dani-yakir.github.io/russian-trainer/

Everything runs in the browser; progress is saved in the browser's localStorage on each device.

## Pages

- `index.html` – the trainer (loads `data.js`, and `sents.js` when the sentence game opens)
- `zaliznyak.html` – noun declension patterns, mapped to Zaliznyak's types
- `zaliznyak_verbs.html` – verb conjugation patterns

## Building

```sh
python build_data.py raw .        # data.js from the sources in raw/
python tools/build_sentences.py … # sents.js (needs slovnet + navec)
python make_single.py .           # russian-trainer.html, one portable file
```

`raw/` is not in the repository (several GB); the fetch scripts in the root and in `tools/` download it again.

## Data sources and licences

- Dictionary, forms, translations, aspect partners: [OpenRussian](https://en.openrussian.org) (CC BY-SA 4.0)
- Stress, Zaliznyak types, aspect: [Wiktionary](https://ru.wiktionary.org) via [kaikki.org](https://kaikki.org) (CC BY-SA)
- Frequency: Lyashevskaya & Sharov, *Frequency dictionary of modern Russian* (RNC, 2011); [OpenSubtitles word counts](https://github.com/hermitdave/FrequencyWords) (CC BY-SA 4.0)
- Word vectors for "close in meaning" distractors: [RusVectōrēs](https://rusvectores.org)
- Sentences: public-domain works from [Wikisource](https://ru.wikisource.org), tagged with [Natasha slovnet](https://github.com/natasha/slovnet)

Data derived from CC BY-SA sources is shared under CC BY-SA 4.0.
