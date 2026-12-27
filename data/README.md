# SMARD actual electricity consumption snapshot

## Provenance

The dataset owner confirmed that this file came from a single SMARD/Bundesnetzagentur
export without manually combining files. The export settings were:

| Setting | Value |
| --- | --- |
| Country | Germany |
| Category | Actual consumption |
| Period | January 2021 through November 2026 |
| Resolution | 15 minutes |
| Retrieval date | Unknown |

Raw file: `data/raw/Actual_consumption_202101010000_202612010000_Quarterhour.csv`

Measured SHA-256: `829eafa9039d7d3a2bee84f7b351459a87818f9d90e11971d01ee6c548ee4411`

To verify it from the repository root:

```bash
shasum -a 256 data/raw/Actual_consumption_202101010000_202612010000_Quarterhour.csv
```

[SMARD's documentation](https://www.smard.de/home/ueber-smard) describes a two-year
limit for a single-file download. That conflicts with the duration of this snapshot
and the owner's account of how it was exported. The discrepancy remains unresolved.
SMARD can revise historical values; the snapshot hash identifies these exact bytes,
not what would have been available at an earlier forecast origin.

## License and attribution

Source and attribution: **Bundesnetzagentur | SMARD.de**.
See the [SMARD data portal](https://www.smard.de/), [data-use terms](https://www.smard.de/home/datennutzung),
and [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
Retain attribution and the license link when redistributing the data, and indicate any changes.
