"""Build synthetic PDF test resumes into tests/fixtures/ (needs reportlab). No real personal data."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
W, H = A4

JOBS = [
    ("Senior Software Engineer", "Northwind Technologies Pvt Ltd", "Bengaluru, India", "Mar 2022 - Present", [
        "Built 14 REST APIs in Python and FastAPI that serve 2 million requests per day",
        "Reduced p95 latency by 42% by adding Redis caching and tuning PostgreSQL queries",
        "Led a team of 4 engineers to migrate 9 services to Kubernetes on AWS",
        "Automated CI/CD pipelines with GitHub Actions, cutting release time from 2 days to 3 hours"]),
    ("Software Engineer", "Contoso Solutions Ltd", "Pune, India", "Jul 2019 - Feb 2022", [
        "Designed a Kafka event pipeline that processes 30 million records per day",
        "Improved test coverage from 55% to 88% with pytest across 6 repositories",
        "Mentored 3 interns and reviewed 200+ pull requests"]),
]


def single_column(path: Path, hidden: bool = False) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("Arjun Mehta - Resume")
    c.setAuthor("Arjun Mehta")
    y = H - 60
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(W / 2, y, "Arjun Mehta")
    y -= 18
    c.setFont("Helvetica", 10.5)
    c.drawCentredString(W / 2, y, "Backend Engineer")
    y -= 14
    c.drawCentredString(W / 2, y, "arjun@arjunmehta.dev | +91 98200 12345 | linkedin.com/in/arjunmehta | github.com/arjunmehta")
    y -= 14
    c.drawCentredString(W / 2, y, "Bengaluru, Karnataka")

    def heading(text):
        nonlocal y
        y -= 24
        c.setFont("Helvetica-Bold", 12)
        c.drawString(54, y, text)
        y -= 4

    def line(text, bold=False, indent=0):
        nonlocal y
        y -= 14
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 10.5)
        c.drawString(54 + indent, y, text)

    heading("SUMMARY")
    line("Backend engineer with 7 years of experience building Python services on AWS. Led migrations to")
    line("Kubernetes and cut latency by 42% for a payments platform used by 2 million customers.")
    heading("WORK EXPERIENCE")
    for title, company, loc, dates, bullets in JOBS:
        y -= 16
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(54, y, f"{title} | {company} | {loc}")
        c.setFont("Helvetica", 10.5)
        c.drawRightString(W - 54, y, dates)
        for b in bullets:
            line("-  " + b, indent=6)
    heading("SKILLS")
    line("Languages: Python, Go, SQL, JavaScript")
    line("Frameworks: FastAPI, Django, React")
    line("Cloud & DevOps: AWS, Docker, Kubernetes, Terraform, GitHub Actions, CI/CD")
    line("Databases: PostgreSQL, Redis, Kafka")
    heading("EDUCATION")
    line("Bachelor of Technology (B.Tech) in Computer Science | National Institute of Technology")
    line("Jun 2019 | CGPA: 8.4/10")
    if hidden:
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica", 6)
        c.drawString(54, 60, "kubernetes terraform kafka graphql rust scala hadoop spark airflow snowflake")
        c.setFillColorRGB(0, 0, 0)
    c.save()


def two_column(path: Path) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(40, H - 50, "Arjun Mehta")
    left = ["CONTACT", "arjun@arjunmehta.dev", "+91 98200 12345", "Bengaluru, Karnataka", "", "SKILLS", "Python",
            "FastAPI", "Django", "PostgreSQL", "Redis", "Docker", "Kubernetes", "AWS", "Terraform", "", "EDUCATION",
            "B.Tech Computer Science", "NIT, 2019"]
    y = H - 90
    for t in left:
        if t:
            c.setFont("Helvetica-Bold" if t.isupper() and len(t) < 12 else "Helvetica", 10)
            c.drawString(40, y, t)
        y -= 15
    y = H - 90
    c.setFont("Helvetica-Bold", 10)
    c.drawString(230, y, "WORK EXPERIENCE")
    for title, company, loc, dates, bullets in JOBS:
        y -= 18
        c.setFont("Helvetica-Bold", 10)
        c.drawString(230, y, f"{title}, {company}")
        y -= 13
        c.setFont("Helvetica", 10)
        c.drawString(230, y, dates)
        for b in bullets:
            words, cur = b.split(), "\u2022 "
            for w in words:
                if c.stringWidth(cur + w, "Helvetica", 10) > 320:
                    y -= 13
                    c.drawString(230, y, cur)
                    cur = "   " + w + " "
                else:
                    cur += w + " "
            y -= 13
            c.drawString(230, y, cur)
    c.save()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    single_column(OUT / "Arjun_Mehta_Resume.pdf")
    single_column(OUT / "hidden_text.pdf", hidden=True)
    two_column(OUT / "two_column.pdf")
    print("Wrote fixtures to", OUT)
