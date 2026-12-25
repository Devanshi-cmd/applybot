from docx import Document
from dotenv import load_dotenv
load_dotenv()
import os

def make_docx(resume_json,filename):

    doc=Document()

    doc.add_heading(resume_json['name'],level=0)
    EMAIL=os.getenv("EMAIL")
    PHONE=os.getenv("PHONE")
    LINKEDIN=os.getenv("LINKEDIN")
    GITHUB=os.getenv("GITHUB")

    doc.add_paragraph(EMAIL + " | "+PHONE+ " | "+LINKEDIN+ " | "+GITHUB)

    doc.add_heading('Skills',level=1)
    doc.add_paragraph(", ".join(resume_json['skills']))

    doc.add_heading('Projects',level=1)
    for pro in resume_json['projects']:
        p=doc.add_paragraph()
        p.add_run(pro['title']).bold=True
        doc.add_paragraph("Tech: " + ", ".join(pro['techstack']))
        for bullet in pro['bullets']:
            doc.add_paragraph(bullet,style='List Bullet')

    doc.add_heading('Education',level=1)
    for edu in resume_json['education']:
        doc.add_paragraph(edu,style='List Bullet')

    doc.add_heading('Achievements',level=1)
    for achievement in resume_json['achievements']:
        doc.add_paragraph(achievement,style='List Bullet')

    doc.add_heading("Leadership",level=1)
    for leadership in resume_json['leadership']:
        p=doc.add_paragraph()
        p.add_run(leadership['title']).bold=True

        p.add_run(" - " + leadership['organisation']+ " | " + leadership['duration'])
        for bullet in leadership['bullets']:
            doc.add_paragraph(bullet,style='List Bullet')

    path=f"resumes/{filename}.docx"
    doc.save(path)
    return path

