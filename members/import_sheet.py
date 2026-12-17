"""Turn the filled-in members spreadsheet (dais-lab-members.xlsx) into member files.

Run from the repository root:  python3 members/import_sheet.py path/to/dais-lab-members.xlsx
Then check:                    python3 members/check.py
Needs:                         pip install openpyxl

Each row with a name becomes members/<file-id>.json (new people get an id made from their name),
and members/index.json is updated. The grey example row and section-title rows are skipped.
Existing files are rewritten from the sheet, keeping anything the sheet has no column for.
"""
import json, os, re, sys, unicodedata
from openpyxl import load_workbook

here = os.path.dirname(os.path.abspath(__file__))
ROLES = json.load(open(os.path.join(here, "_schema.json")))["properties"]["role"]["enum"]
LINKS = {"Website": "website", "Google Scholar": "google_scholar", "DBLP": "dblp", "ORCID": "orcid", "GitHub": "github", "LinkedIn": "linkedin"}

def text(v):
    return "" if v is None else str(v).strip()

def year(v):
    t = text(v)
    if not t: return None
    m = re.fullmatch(r"(\d{4})(\.0)?", t)
    if not m: raise ValueError(f"'{t}' is not a year")
    return int(m.group(1))

def slug(name):
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")

def main(path):
    ws = load_workbook(path, data_only=True)["Members"]
    head = None
    for r in ws.iter_rows(values_only=True):
        if r and text(r[0]) == "File ID": head = [text(c) for c in r]; break
    if not head: sys.exit("Couldn't find the header row (a row starting with 'File ID') on the Members sheet.")
    col = {h.split(" *")[0].split(" (")[0]: i for i, h in enumerate(head) if h}
    index = json.load(open(os.path.join(here, "index.json")))
    written, problems = [], 0
    started = False
    for n, r in enumerate(ws.iter_rows(values_only=True), 1):
        if not started:
            started = r and text(r[0]) == "File ID"; continue
        g = lambda k: r[col[k]] if col.get(k) is not None and col[k] < len(r) else None
        name, cat, fid = text(g("Full name")), text(g("Category")), text(g("File ID"))
        if not name or fid == "(example)" or name.lower().startswith("example:"): continue
        try:
            alumni = cat.lower() == "alumni"
            role = text(g("Role held")) if alumni else cat
            if role not in ROLES:
                raise ValueError(f"category/role '{role or '(empty)'}' should be one of: {', '.join(ROLES)}" + (" (fill in 'Role held' for alumni)" if alumni else ""))
            fid = fid or slug(name)
            fpath = os.path.join(here, fid + ".json")
            m = json.load(open(fpath, encoding="utf-8")) if os.path.exists(fpath) else {"$schema": "./_schema.json"}
            m.update({"name": name, "preferred_name": text(g("Preferred name")), "role": role,
                      "status": "alumni" if alumni else "current",
                      "start_year": year(g("Start year")), "end_year": year(g("End year")),
                      "research_topic": text(g("Research topic")), "bio": text(g("Bio")),
                      "email": text(g("Email")),
                      "links": {v: text(g(k)) for k, v in LINKS.items()},
                      "supervisors": [s.strip() for s in text(g("Supervisors")).split(";") if s.strip()],
                      "funding": text(g("Funding")), "thesis_title": text(g("Thesis title")),
                      "now_at": text(g("Now at")),
                      "show_on_website": text(g("Show on website")).lower() != "no"})
            photo = text(g("Photo"))
            if photo and photo.lower() != "will send": m["photo"] = photo
            m.setdefault("photo", "")
            m["education"] = [{"degree": text(g(f"Degree {i}: degree")), "field": text(g(f"Degree {i}: field")),
                               "institution": text(g(f"Degree {i}: institution")), "year": year(g(f"Degree {i}: year"))}
                              for i in (1, 2) if any(text(g(f"Degree {i}: {k}")) for k in ("degree", "field", "institution", "year"))]
            m["selected_publications"] = [{"title": text(g(f"Paper {i}: title")), "venue": text(g(f"Paper {i}: venue")),
                                           "year": year(g(f"Paper {i}: year")), "url": text(g(f"Paper {i}: link"))}
                                          for i in (1, 2, 3) if text(g(f"Paper {i}: title"))]
            json.dump(m, open(fpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2); open(fpath, "a").write("\n")
            if fid + ".json" not in index: index.append(fid + ".json")
            written.append(f"{fid}.json ({name}, {'alumni' if alumni else role})")
        except ValueError as e:
            problems += 1; print(f"Row {n} ({name}): {e}")
    json.dump(sorted(index), open(os.path.join(here, "index.json"), "w"), indent=2); open(os.path.join(here, "index.json"), "a").write("\n")
    print(f"Wrote {len(written)} member files:"); [print("   ", w) for w in written]
    if problems: sys.exit(f"{problems} row(s) need fixing (see above).")

if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
