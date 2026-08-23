# Demo data attribution

The original demonstration records are the Wine Recognition dataset from the
UCI Machine Learning Repository.

- Source: https://archive.ics.uci.edu/dataset/109/wine
- DOI: https://doi.org/10.24432/C5PC7J
- Creators: Stefan Aeberhard and M. Forina
- License: Creative Commons Attribution 4.0 International (CC BY 4.0)

`data/source/wine_recognition_original.csv` is a reproducible copy obtained
through scikit-learn's `load_wine` loader. The source dataset contains chemical
measurements from wines grown in the same region of Italy.

`data/demo/wine_recognition_messy.csv` is a portfolio demonstration derivative.
It retains the real measurements and adds deterministic, disclosed quality
problems such as duplicate rows, missing-value tokens, inconsistent categories,
formatted numeric text, whitespace, and a small number of invalid sentinel
values. Those injected problems are synthetic; the underlying observations are
real. See `scripts/create_demo_data.py` for the complete transformation.

The Python code in this repository is covered by the repository's MIT license.
The dataset and derivatives remain subject to the source dataset's CC BY 4.0
terms.
