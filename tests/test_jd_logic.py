"""Regression tests for how a job description is read, and for inputs that used to be scored wrongly."""
from datetime import date

import pytest

from resume_ats.parse_jd import parse_jd
from resume_ats.pipeline import analyze
from resume_ats.server import _config, data_bundle

AS_OF = date(2026, 12, 25)
RESUME = """Asha Rao
asha@example.com | +91 9876543210

EXPERIENCE
Software Engineer, Initech                                   Jan 2020 - Present
- Built data pipelines in Python and Airflow on GCP for 12 teams
- Wrote React components for the admin dashboard

EDUCATION
B.E. Computer Science, VTU, 2019

SKILLS
Python, Airflow, GCP, React, SQL
"""


def jd_of(line):
    return parse_jd("Data Engineer\nRequirements\n- " + line, data_bundle(), _config("", ""))


def report(resume=RESUME, requirement="", name="resume.txt", jd=None):
    jd = jd if jd is not None else ("Data Engineer\nRequirements\n- " + requirement if requirement else "")
    data = resume if isinstance(resume, bytes) else resume.encode("utf-8")
    return analyze(data, name, data=data_bundle(), cfg=_config("", ""), as_of=AS_OF, jd_text=jd).report


def table(rep):
    return {k["canonical"]: k for k in rep["keyword_table"]}


@pytest.mark.parametrize("line, dropped", [
    ("No experience with Rust is required", ["Rust"]),
    ("We do not use PHP", ["PHP"]),
    ("Experience with Rust is not needed", ["Rust"]),
    ("Python and Go, not Java", ["Java"]),
    ("No Rust, Scala or PHP experience needed", ["PHP", "Rust", "Scala"]),
])
def test_skills_the_jd_rules_out_are_not_requirements(line, dropped):
    jd = jd_of(line)
    assert jd.not_needed == dropped
    assert not {s["canonical"] for s in jd.skills} & set(dropped)
    assert any("not needed" in w for w in jd.warnings)


@pytest.mark.parametrize("line, kept", [
    ("Languages including but not limited to Python and Java", {"Python", "Java"}),
    ("Not only Python but also Java", {"Python", "Java"}),
    ("Python is required. No exceptions. Java is required", {"Python", "Java"}),
    ("We do not use PHP and you need Python", {"Python"}),
    ("SQL and NoSQL databases", {"SQL", "NoSQL", "DBMS"}),
])
def test_negation_does_not_spread(line, kept):
    assert {s["canonical"] for s in jd_of(line).skills} == kept


def test_not_required_but_a_plus_is_preferred():
    jd = jd_of("Rust is not required but a plus")
    assert [(s["canonical"], s["requirement"]) for s in jd.skills] == [("Rust", "preferred")] and not jd.not_needed


def test_react_native_is_not_react():
    assert [s["canonical"] for s in jd_of("React (not React Native)").skills] == ["React"]
    rep = report(RESUME.replace("React components", "React Native screens").replace("GCP, React, SQL", "GCP, SQL"), "React")
    assert table(rep)["React"]["status"] == "missing"
    assert table(report(RESUME.replace("on GCP", "on AWS Lambda"), "AWS"))["AWS"]["status"] == "exact"      # the general rule still holds


@pytest.mark.parametrize("line", ["Experience with AWS, Azure or GCP", "Proficiency in one of: Java, Python, C++",
                                  "A provider such as AWS, Azure, GCP", "Python and/or Scala"])
def test_one_alternative_is_enough(line):
    rep = report(requirement=line)
    assert rep["coverage"]["grade"] in ("A", "B") and rep["coverage"]["basic_met"] == rep["coverage"]["basic_total"] == 1
    others = [k for k in rep["keyword_table"] if k["status"] == "excluded"]
    assert others and all("any one of" in k["note"] for k in others)
    assert not [p for p in rep["suggestions"]["missing_required"]]


def test_alternatives_all_missing_count_once():
    rep = report(requirement="Experience with AWS or Azure")
    t = table(rep)
    assert (t["AWS"]["status"], t["Microsoft Azure"]["status"]) == ("missing", "excluded")
    assert "any one of" in t["AWS"]["note"] and rep["coverage"]["basic_total"] == 1


def test_lists_that_are_not_alternatives_stay_required():
    assert report(requirement="Python, Java and Scala")["coverage"]["basic_total"] == 3
    assert report(requirement="Python or Java")["coverage"]["basic_total"] == 1
    rep = report(jd="Data Engineer\nRequirements\n- Python or Java\n- Java")       # Java is also asked for on its own
    assert rep["coverage"]["basic_total"] == 2


@pytest.mark.parametrize("line, years", [
    ("10 years of history as a company; 2+ years experience in SQL", 2), ("18+ years old; 3 years experience", 3),
    ("Founded 12 years ago. 4 years of experience", 4), ("over a decade of experience", 10),
    ("7+ yrs exp", 7), ("5 years in backend roles", 5), ("Experience: 2 to 4 years", 2), ("Must be 21 years of age", None),
])
def test_years_of_experience(line, years):
    assert jd_of(line).min_years == years


@pytest.mark.parametrize("line, required, preferred", [
    ("Master's degree preferred; Bachelor's required", "bachelor", "master"),
    ("Bachelor's degree required, Master's preferred", "bachelor", "master"),
    ("Bachelor's or Master's degree preferred", None, "bachelor"),
    ("Bachelor's degree in Computer Science", "bachelor", None),
])
def test_degree_labels_apply_per_clause(line, required, preferred):
    jd = jd_of(line)
    assert (jd.degree_level, jd.degree_preferred_level) == (required, preferred)


def test_knockout_wording_is_not_a_keyword():
    rep = report(requirement="Must have valid work authorization; willing to relocate to Pune. Based in Navi Mumbai")
    assert rep["keyword_table"] == []
    assert {k["rule_id"] for k in rep["knockouts"]} >= {"KO-04", "KO-05"}
    assert "Authentication" in table(report(requirement="OAuth authentication and authorization"))      # the real skill still counts


def test_copying_the_jd_does_not_pay():
    jd = (pytest.importorskip("pathlib").Path(__file__).parent / "fixtures" / "jd_backend.txt").read_text(encoding="utf-8")
    honest, stuffed = report(jd=jd), report(RESUME + "\n" + jd, jd=jd)
    score = lambda r: float(r["scores"]["overall"]["score"])
    assert {r["rule_id"]: r["status"] for r in stuffed["rule_results"]}["STUFF-06"] == "fail"
    assert score(stuffed) <= 50 and score(stuffed) < score(honest)
    listed = report(RESUME + "\nSKILLS\n" + ", ".join(k["term"] for k in honest["keyword_table"]), jd=jd)
    assert score(listed) < score(honest)


def test_text_encodings():
    for raw in (RESUME.encode("utf-16"), RESUME.replace("Rao", "Raó").encode("cp1252"), b"\xef\xbb\xbf" + RESUME.encode("utf-8")):
        rep = report(raw)
        assert rep["fatal"] is None and rep["parsed"]["contact"]["name"].startswith("Asha Ra")
        assert rep["parsed"]["contact"]["emails"] == ["asha@example.com"]
    rep = report(bytes(range(256)) * 20)
    assert rep["fatal"]["code"] == "unsupported" and ".txt files" not in rep["fatal"]["message"]


@pytest.mark.parametrize("name", ["José García", "Zoë Müller-Schmidt", "Renée O'Brien", "Nguyễn Văn An"])
def test_names_with_accents(name):
    assert report(RESUME.replace("Asha Rao", name))["parsed"]["contact"]["name"] == name


def test_other_languages_get_a_warning():
    rule = lambda rep: {r["rule_id"]: r for r in rep["rule_results"]}["LANG-08"]
    hindi = report("आशा राव\nasha@example.com\n\nअनुभव\nसॉफ्टवेयर इंजीनियर, इनिटेक 2020 - 2024\n- पायथन में डेटा पाइपलाइन बनाई\n")
    assert rule(hindi)["status"] == "warn" and any(f["rule_id"] == "LANG-08" for f in hindi["fix_list"])
    french = report("Marie Dupont\nmarie@example.com\n\nEXPERIENCE\nIngénieure logiciel, Initech 2020 - 2024\n"
                    + "- Développement des pipelines de données pour les équipes produit et les clients internes\n" * 12)
    assert rule(french)["status"] == "warn"
    assert rule(report())["status"] == "pass"
    fix = __import__("pathlib").Path(__file__).parent / "fixtures"
    for f in ("resume_weak.txt", "Arjun_Mehta_Resume.pdf", "resume_latex.tex"):
        assert rule(report((fix / f).read_bytes(), name=f))["status"] == "pass", f


def test_future_months_are_not_experience():
    two = RESUME.replace("EDUCATION", "Analyst, Future Co                                  Jan 2027 - Mar 2028\n- Analysed data\n\nEDUCATION")
    months = lambda r: r["parsed"]["derived"]["total_experience_months"]
    assert months(report(two)) == months(report()) == 84
