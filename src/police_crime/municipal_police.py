"""
Read the yearly municipal police staffing files (2013-2024).

Source: Ministry of the Interior, data.gouv.fr
https://www.data.gouv.fr/fr/datasets/police-municipale-effectifs-par-commune/

Problem: each year uses a different layout (xls / xlsx / ods, shifted
columns, department written in many ways) and there is no INSEE code.
This module:
    1. reads the 12 files into one table (one row = one commune x one year);
    2. links each row to an official INSEE commune code;
    3. aggregates to one row per commune and year.

Usage in the notebook:
    from police_crime.municipal_police import load_staffing, add_insee_code, staffing_by_commune
    pm = add_insee_code(load_staffing())
    staff = staffing_by_commune(pm)
"""

import re
import unicodedata

import pandas as pd

from police_crime.paths import POLICE_DIR, COMMUNES_FILE

# One file per year (file names follow no common rule)
FILES = {
    2013: "Effectifs_police_municipale_2013.xlsx",
    2014: "PM_enquete_2014_communes_ASVP.xlsx",
    2015: "2015.xls",
    2016: "Effectifs_police_municipale_au_31_decembre_2016.ods",
    2017: "effectifs-police-municipale-2017.ods",
    2018: "effectifs-police-municipale-2018-1.ods",
    2019: "effectifs-police-municipale-2019-.ods",
    2020: "effectifs-de-police-municipale-2020.ods",
    2021: "enquete-pm-2021.xlsx",
    2022: "enquete-pm-2022.ods",
    2023: "enquete-stats-pm-2023-pour-publication.ods",
    2024: "enquete-stats-pm-2024.ods",
}


# ---------------------------------------------------------------------------
# 1. Normalise commune names
# ---------------------------------------------------------------------------
# Names are typed by hand: "Seyne-sur-Mer (La)", "SEYNE/MER (la)",
# "Villeneuve d’Ascq", "* ERMONT"... We bring them to one standard form
# (upper case, no accents, no hyphens) so they can be compared with the
# official list of communes.
def normalise_name(name) -> str:
    s = str(name).replace("\xa0", " ").replace("’", "'").replace("–", "-")
    # "œ" and "æ" would vanish when accents are removed: spell them out
    s = s.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae").replace("Æ", "AE")
    s = s.replace("*", " ").strip()
    # "Commune de Belfort", "Ville de Belfort", "Mairie de Narbonne" -> "Belfort"
    s = re.sub(r"^(COMMUNE|VILLE|MAIRIE)\s+(DE|D')\s*", "", s, flags=re.I)

    # "Seyne-sur-Mer (La)" -> "La Seyne-sur-Mer"
    m = re.match(r"^(.*?)\s*\((LA|LE|LES|L')\)\s*$", s, re.I)
    if m:
        s = m.group(2) + " " + m.group(1)

    # Drop comments in brackets: "BELLEY (autorité ...)"
    s = re.sub(r"\(.*?(\)|$)", " ", s)

    # Abbreviations: "ROQUEBRUNE S/ARGENS" -> "ROQUEBRUNE SUR ARGENS"
    s = re.sub(r"\bS/\s*", "SUR ", s, flags=re.I)
    s = s.replace("/", " SUR ")

    # Remove accents, upper case
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper()

    # Hyphens, apostrophes, dots -> spaces; "ST" -> "SAINT"
    s = re.sub(r"[-'`.,]", " ", s)
    s = re.sub(r"\bSTE\b", "SAINTE", s)
    s = re.sub(r"\bST\b", "SAINT", s)
    return re.sub(r"\s+", " ", s).strip()


def without_article(name: str) -> str:
    """Remove a leading article from a normalised name: 'LE TAMPON' -> 'TAMPON'."""
    return re.sub(r"^(LE|LA|LES|L)\s+", "", name)


# ---------------------------------------------------------------------------
# 2. Recognise the department
# ---------------------------------------------------------------------------
# Depending on the year, the first column holds "Ain (01)", "Aube 10", "-2",
# "07 Ardèche", "Ain" or just "1". We first try to match a department NAME
# (official list in the SSMSI file), then a department NUMBER.
def _department_names() -> dict:
    labels = pd.read_excel(COMMUNES_FILE, sheet_name="libelles supracommunaux", dtype=str)
    depts = labels[labels["NIVGEO"] == "DEP"]
    names = {}
    for code, name in zip(depts["CODGEO"], depts["LIBGEO"]):
        names[normalise_name(name)] = code
        names[without_article(normalise_name(name))] = code
    return names


def _department_code(value, dept_names: dict):
    v = str(value).replace("\xa0", " ").strip()
    if not v or v == "nan" or "TOTAL" in v.upper():
        return None
    # a) department name, digits removed: "Aube 10" -> "AUBE"
    name = normalise_name(re.sub(r"\d+", "", v))
    if name in dept_names:
        return dept_names[name]
    # b) number alone or with text: "1", "-2", "1.0", "Gap (05)", "07 Ardèche", "2A"
    m = re.search(r"\b(2[AB]|9[78]\d|\d{1,2})\b", v.upper())
    if m and re.fullmatch(
        r"[-\s]*\(?(\d{1,3}|2[AB])\)?(\.0)?|.*\D\s*\(?\d{1,3}\)?|\d{1,2}\s+\D.*", v.upper()
    ):
        return m.group(1).zfill(2)
    # c) anything else (e.g. a prefecture name like "Bourg en Bresse"): not a department
    return None


# ---------------------------------------------------------------------------
# 3. Read one year
# ---------------------------------------------------------------------------
def read_year(year: int, dept_names: dict | None = None) -> pd.DataFrame:
    if dept_names is None:
        dept_names = _department_names()

    raw = pd.read_excel(POLICE_DIR / FILES[year], sheet_name=0, header=None)

    # Position of the useful columns (0-based)
    if year <= 2016:                      # old layout, no population
        col_name, col_pop, col_officers, col_wardens = 1, None, 2, 3
    elif year == 2017:                    # population added in column 2
        col_name, col_pop, col_officers, col_wardens = 1, 2, 3, 4
    elif year <= 2020:                    # new layout
        col_name, col_pop, col_officers, col_wardens = 3, 4, 5, 6
    else:                                 # 2021+: "shared officers" column inserted
        col_name, col_pop, col_officers, col_wardens = 3, 4, 6, 7

    rows = []
    dept = None
    for _, r in raw.iterrows():
        # National and department totals: skip
        if "TOTAL" in str(r[0]).upper():
            continue
        # Update the current department when a new one appears
        code = _department_code(r[0], dept_names)
        if code:
            dept = code

        name = r[col_name]
        officers = pd.to_numeric(r[col_officers], errors="coerce")
        # Keep only real commune rows: known department, a name that is not
        # a number, and a numeric staff count
        if dept is None or pd.isna(name) or pd.isna(officers):
            continue
        if re.fullmatch(r"[\d.\s]+", str(name)) or re.search(r"TOTAL|Liste des", str(name), re.I):
            continue

        rows.append({
            "year": year,
            "dept": dept,
            "raw_name": str(name).strip(),       # name as written in the file
            "name": normalise_name(name),        # normalised name (for matching)
            "file_pop": pd.to_numeric(r[col_pop], errors="coerce") if col_pop is not None else float("nan"),
            "officers": officers,                # municipal police officers
            "wardens": pd.to_numeric(r[col_wardens], errors="coerce"),   # ASVP (parking/traffic wardens)
        })
    return pd.DataFrame(rows)


def load_staffing(years=None) -> pd.DataFrame:
    """One table with all requested years (default: 2013-2024)."""
    years = years or list(FILES)
    dept_names = _department_names()
    return pd.concat([read_year(y, dept_names) for y in years], ignore_index=True)


# ===========================================================================
# Link each row to an INSEE commune code
# ===========================================================================
# The police files only give a name and a department. We compare them with
# the official list of communes (2026 geography, same as the crime data) in
# 5 successive passes. Each row keeps the pass that worked ("method" column).

# Manual fixes: (department, normalised name) -> INSEE code.
# Typos, old names, communes merged since (e.g. Pierrefitte merged into
# Saint-Denis in 2025, Lomme associated with Lille).
CORRECTIONS = {
    # typos / abbreviations
    ("63", "CLERMONT FD"): "63113",
    ("11", "CARCASONNE"): "11069",
    ("11", "MAIRIE DE NARBONNE"): "11262",
    ("52", "SAINT DIZER"): "52448",
    ("74", "CHAMONIX MT BLANC"): "74056",
    ("59", "LYZ LEZ LANNOY"): "59367",
    ("59", "GRANDE SY NTHE"): "59271",
    ("59", "BRUAY SUR ESCAUT"): "59112",
    ("76", "SANT ETIENNE DU ROUVRAY"): "76575",
    ("76", "MONT SAIN AIGNAN"): "76451",
    ("94", "LE PERRREUX SUR MARNE"): "94058",
    ("94", "LHAY LES ROSES"): "94038",
    ("94", "LA QUEUE EN BRYE"): "94060",
    ("95", "SOISSY SOUS MONTMORENCY"): "95598",
    ("95", "SOISY SUR MONTMORENCY"): "95598",
    ("95", "BEAUCHAMPS"): "95051",
    ("14", "OUISTEHAM"): "14488",
    ("69", "RILLEUX LA PAPE"): "69286",
    ("92", "LA GARENNES COLOMBES"): "92035",
    ("62", "VERQUUIN"): "62848",
    ("57", "FREMING MERLEBACH"): "57240",
    ("26", "SAINT PAULTROIS CHATEAUX"): "26324",
    ("976", "MTZAMBORO"): "97612",
    ("976", "M TZAMBORO"): "97612",
    ("976", "MTSANGAMOUJI"): "97613",
    ("06", "SAINT LAURENT DUR VAR"): "06123",
    ("94", "VILLEUNEUVE LE ROI SUR ABLON SUR SEINE"): "94077",
    ("69", "SAINTYE FOY LES LYON"): "69202",
    ("13", "LANCON DE PROVENCE"): "13051",
    # incomplete names that the "name prefix" pass cannot find
    ("69", "DECINES"): "69275",
    ("63", "COURNON"): "63124",
    ("44", "LA BAULE"): "44055",
    ("76", "ELBEUF SUR SEINE"): "76231",
    ("31", "GRENADE SUR GARONNE"): "31232",
    ("62", "ETAPLES SUR MER"): "62318",
    ("11", "FLEURY D AUDE"): "11145",
    ("22", "BREHAT"): "22016",
    # communes merged or renamed since (linked to the current commune)
    ("91", "COURCOURONNES"): "91228",
    ("50", "CHERBOURG OCTEVILLE"): "50129",
    ("74", "ANNECY LE VIEUX"): "74010",
    ("74", "SEYNOD"): "74010",
    ("74", "METZ TESSY"): "74112",
    ("59", "LOMME"): "59350",
    ("59", "SAINT POL SUR MER"): "59183",
    ("69", "OULLINS"): "69149",
    ("69", "PIERRE BENITE"): "69149",
    ("78", "LE CHESNAY"): "78158",
    ("01", "BELLEGARDE SUR VALSERINE"): "01033",
    ("27", "AUBEVOYE"): "27022",
    ("93", "PIERREFITTE SUR SEINE"): "93066",
    ("93", "PIERREFITTE"): "93066",
}

# Rows describing an inter-municipal police (metropolis, community of
# communes, syndicate...): their officers cover several communes and cannot
# be assigned to one. They are left unlinked (empty code).
INTERCOMMUNAL_PATTERN = (r"METROPOLE|EPCI|COMMUNAUTE|AGGLO|\bCA\b|\bCC\b|\bCDC\b|\bCOM COM|"
                         r"SYNDICAT|SIVOM|SIVU|INTERCOMMUNAL|PLURICOMMUNAL|\bCOMMUNES\b|CARPF|CAVAM|\bCCST\b")

# Pacific territories: not in the SSMSI crime data
PACIFIC = {"975", "977", "978", "986", "987", "988"}

# Shared police written in a different order depending on the year:
# always linked to Saint-Cyprien, the largest of the three communes
CORRECTIONS[("66", normalise_name("ALENYA/LATOUR BAS ELNE/SAINT CYPRIEN"))] = "66171"


def load_communes() -> pd.DataFrame:
    """Official list of communes (code, name, department) from the SSMSI file."""
    ref = pd.read_excel(COMMUNES_FILE, sheet_name="zonages supracommunaux",
                        dtype=str, usecols=["CODGEO", "LIBGEO", "DEP"])
    ref = ref.rename(columns={"CODGEO": "insee_code", "LIBGEO": "official_name", "DEP": "dept"})
    ref["name"] = ref["official_name"].map(normalise_name)
    ref["name_na"] = ref["name"].map(without_article)
    return ref


def _unique(table, key, value):
    """Dictionary key -> code, dropping ambiguous keys (homonyms)."""
    count = table.groupby(key)[value].transform("nunique")
    t = table[count == 1].drop_duplicates(key)
    return dict(zip(t[key].apply(tuple, axis=1) if isinstance(key, list) else t[key], t[value]))


def add_insee_code(pm: pd.DataFrame) -> pd.DataFrame:
    ref = load_communes()
    pm = pm.copy()
    pm["name_na"] = pm["name"].map(without_article)
    pm["insee_code"] = None
    pm["method"] = None
    pm["intercommunal"] = pm["name"].str.contains(INTERCOMMUNAL_PATTERN, regex=True)

    def apply(codes, method):
        todo = pm["insee_code"].isna() & codes.notna() & ~pm["intercommunal"]
        pm.loc[todo, "insee_code"] = codes[todo]
        pm.loc[todo, "method"] = method

    # Pass 1: same name, same department
    d1 = _unique(ref, ["dept", "name"], "insee_code")
    apply(pd.Series([d1.get(k) for k in zip(pm.dept, pm.name)], index=pm.index), "1_exact")

    # Pass 2: same name without article ("TAMPON" = "LE TAMPON")
    d2 = _unique(ref, ["dept", "name_na"], "insee_code")
    apply(pd.Series([d2.get(k) for k in zip(pm.dept, pm.name_na)], index=pm.index), "2_no_article")

    # Pass 3: manual fixes
    apply(pd.Series([CORRECTIONS.get(k) for k in zip(pm.dept, pm.name)], index=pm.index), "3_manual")

    # Pass 4: name prefix, same department, only if exactly one commune matches
    #   "SIX FOURS" -> "SIX FOURS LES PLAGES"; "VALLAURIS GOLFE JUAN" -> "VALLAURIS"
    #   (for shared police like "LILLE LOMME", the main commune is kept)
    by_dept = {d: g for d, g in ref.groupby("dept")}
    def prefix(dept, name):
        g = by_dept.get(dept)
        if g is None or len(name) < 4:
            return None
        ok = g[g.name_na.str.startswith(name + " ") | g.name_na.map(lambda o: name.startswith(o + " "))]
        return ok.insee_code.iloc[0] if len(ok) == 1 else None
    remaining = pm["insee_code"].isna()
    apply(pd.Series([prefix(d, n) if r else None for d, n, r in zip(pm.dept, pm.name_na, remaining)],
                    index=pm.index), "4_name_prefix")

    # Pass 5: wrong department in the source (e.g. Aix-en-Provence filed under
    # Aveyron in 2015): accept the name if it exists only once in France
    d5 = _unique(ref, "name_na", "insee_code")
    apply(pd.Series([None if d in PACIFIC else d5.get(n) for d, n in zip(pm.dept, pm.name_na)],
                    index=pm.index), "5_unique_in_france")

    names = dict(zip(ref.insee_code, ref.official_name))
    pm["official_name"] = pm["insee_code"].map(names)
    return pm.drop(columns="name_na")


def staffing_by_commune(pm: pd.DataFrame) -> pd.DataFrame:
    """
    One row per commune (INSEE code) and year.
    - Unlinked rows (inter-municipal police, Pacific...) are dropped.
    - A commune can appear on several rows:
        * duplicate entry ("LA ROQUE SUR CEZE" and "ROQUE SUR CEZE (LA)") -> counted once;
        * communes merged since (Saint-Denis + Pierrefitte in 2024) -> summed.
    """
    ok = pm.dropna(subset=["insee_code"])
    # duplicate entry = same commune, same year, same figures
    ok = ok.drop_duplicates(["insee_code", "year", "officers", "wardens"])
    return (ok.groupby(["insee_code", "year"], as_index=False)
              .agg(official_name=("official_name", "first"),
                   dept=("dept", "first"),
                   officers=("officers", "sum"),
                   wardens=("wardens", "sum"),
                   source_rows=("raw_name", "size")))
