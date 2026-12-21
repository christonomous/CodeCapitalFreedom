# Contributing to *Code, Capital & Freedom*

*Code, Capital & Freedom* is a living **Open Book**. It thrives on rigorous fact-checking, tough counterarguments, fresh empirical research, and clear writing that both professionals and everyday readers can follow.

Because this work represents years of research and personal conviction, **all improvements should converge in this canonical repository** rather than fragmenting across scattered forks. Every accepted contribution makes the shared book stronger for everyone.

---

## What Contributions Are Most Welcome?

1. **Fact-Checks & Updated Data:** Newer statistics (e.g., BIS surveys, World Bank/IMF data, sovereign wealth fund reports, UBI trials) with primary academic or institutional sources.
2. **Counterarguments & Stress Tests:** Found a flaw in an economic model, a market-microstructure edge case, or an overlooked regulatory reality? Open an Issue or propose a balanced addition.
3. **Clarity & Copy-Editing:** Tighter phrasing, typo fixes, or clearer explanations in German (`de/`) or English (`en/`).
4. **Translations:** Interested in translating the book into another language? Open an Issue first so we can coordinate structure and attribution.

---

## Editorial Rules

1. **Keep German (`de/`) and English (`en/`) in Sync:**  
   Whenever you propose a substantive change to a chapter, please update **both** the German and English editions in the same Pull Request (or clearly flag it in the PR if you need help with the other language).
2. **Cite Primary Sources:**  
   Every empirical claim, study, or direct quote must be verifiable and listed in `18_quellen_und_literaturverzeichnis.md` and `18_sources_and_bibliography.md`. Never put paraphrases inside quotation marks.
3. **No Hype, No Advertising, No Fairy-Tale Returns:**  
   This book stays strictly independent, educational, and mathematically honest. Product pitches, affiliate links, or unrealistic return promises will not be merged.

---

## Building the PDF Editions Locally

Requires Python 3 with `reportlab` and `pillow`:

```bash
python3 scripts/build_pdf.py
```

This generates clean print-ready PDFs for both editions in `dist/`:
- `dist/Code_Kapital_Freiheit_v1.0_DE.pdf`
- `dist/Code_Capital_Freedom_v1.0_EN.pdf`

---

## Licensing of Contributions

By submitting a Pull Request to this repository, you agree that your contribution is licensed under the repository's **CC BY-NC-SA 4.0** license (for book content) or **MIT** license (for build scripts). Significant contributors are credited in the repository history and release notes.
