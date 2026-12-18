# More municipal police, less crime?

Data science project, M2 MScT Complex Systems Engineering, Centrale Méditerranée (2026-2027).

**Git repository:** https://github.com/KeosBeozz/municipal-police-crime

## Question

When a French commune strongly increases its municipal police, does its recorded crime fall more than in a commune that does not?

The study covers 862 French communes of 10,000+ inhabitants with known municipal police staff every year from 2016 to 2023. It compares the change in recorded crime in 224 communes that raised their staff by at least 50% with 225 communes where staff stayed stable (control group).

## Main findings

- **No difference**: burglaries, criminal damage, theft without violence and violence outside the family changed the same way in both groups (Mann-Whitney tests, p between 0.40 and 0.97).
- **One weak signal**: vehicle theft fell slightly more where police grew (-25% vs -18%). The gap is not significant after correcting for multiple tests (Holm correction, p = 0.11).

These are associations, not proof of causation. See section 6 of the notebook for the limits.

## Data

| Dataset | Publisher | Link | Files used |
|---|---|---|---|
| Municipal police staff by commune ("Police municipale : effectifs par commune") | Ministry of the Interior | https://www.data.gouv.fr/fr/datasets/police-municipale-effectifs-par-commune/ | 12 yearly files 2013-2024 (`.xls`, `.xlsx`, `.ods`) |
| Recorded crime by commune ("Bases statistiques communale, départementale et régionale de la délinquance enregistrée par la police et la gendarmerie nationales") | SSMSI, Ministry of the Interior | https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales | Commune-level compressed CSV, supplementary file (commune names), metadata PDF. Release produced on 25 June 2026, 2026 geography |

Both datasets are under the Licence Ouverte 2.0. **The raw files are included in the repository** (`data/raw/`, about 48 MB), as downloaded at the end of November 2026, unmodified. The SSMSI replaces its data every year: a new download will give a newer release. Use the files in the repository to reproduce the exact results.

## Repository structure

```
municipal-police-crime/
├── analysis.ipynb                 # the project notebook (sections 1 to 7)
├── src/police_crime/
│   ├── paths.py                   # location of the raw files
│   └── municipal_police.py        # reads the 12 staff files and links them to INSEE codes
├── data/raw/
│   ├── municipal_police/          # 12 yearly staff files (2013-2024)
│   └── crime/                     # SSMSI commune data, supplementary file, metadata
├── pyproject.toml                 # project and dependencies (uv)
├── uv.lock                        # exact dependency versions
└── .python-version                # Python 3.14
```

All cleaning is done in Python (pandas). No intermediate table is written to disk: the notebook starts from the raw files each time.

## How to run

Requirements: [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git. uv installs Python 3.14 if needed.

```bash
git clone https://github.com/KeosBeozz/municipal-police-crime.git
cd municipal-police-crime
uv sync                               # creates .venv with the exact versions from uv.lock
uv run jupyter lab analysis.ipynb     # then "Run > Run All Cells"
```

In VS Code: open the folder, run `uv sync`, open `analysis.ipynb`, select the `.venv` kernel, then "Run All".

Without an interface:

```bash
uv run jupyter nbconvert --to notebook --execute --inplace analysis.ipynb
```

A full run takes about one minute (40 seconds to read the 12 police files). No API key or account is needed.
