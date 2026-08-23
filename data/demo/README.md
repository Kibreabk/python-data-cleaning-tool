# Demonstration data

`wine_recognition_messy.csv` is derived from the real UCI Wine Recognition dataset distributed with scikit-learn. The underlying 178 chemical-analysis observations are real public research data.

To demonstrate cleaning behavior safely, the repository's deterministic script adds transparent data-quality defects to a copy:

- 12 exact ingestion replays
- inconsistent column names
- category capitalization, separators, and extra spaces
- numeric values stored as formatted text
- explicit missing-value tokens
- three impossible alcohol measurements
- two invalid magnesium sentinels

These defects are portfolio test cases; they are not part of the original UCI observations. The original derived source snapshot is preserved in `data/source/wine_recognition_original.csv`.

Source: Aeberhard, S. and Forina, M. (1992), Wine, UCI Machine Learning Repository, DOI `10.24432/C5PC7J`.

License: Creative Commons Attribution 4.0 International. See `DATA_LICENSE.md` at the repository root.

