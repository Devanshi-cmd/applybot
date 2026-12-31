from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from resume_docx import make_docx
from notify import send_document
import copy

load_dotenv()

class TailoredProject(BaseModel):
    title:str
    bullets:list[str]

class TailoredResume(BaseModel):
    skills:list[str]
    projects:list[TailoredProject]
 
model=ChatOpenAI(model="gpt-4o-mini",temperature=0)
structured_model=model.with_structured_output(TailoredResume)

def tailor(job,resume_json):
    job_title=job['title']

    job_skills=", ".join(job['skills'])
    if not job_skills:
        job_skills="not listed"

    original_skills=", ".join(resume_json['skills'])

    projects=[]
    for project in resume_json['projects']:
        tech=", ".join(project['techstack'])
        lines = [f"Title: {project['title']}", f"Tech: {tech}"]
        lines += [f"- {b}" for b in project['bullets']]
        projects.append("\n".join(lines))

    projects_text="\n\n".join(projects)
    prompt=f'''
        You are tailoring a candidate's resume for one specific job.

        Job:
        - Title: {job_title}
        - Skills wanted: {job_skills}

        Candidate's skills:
        {original_skills}

        Candidate's projects:
        {projects_text}

        Your task:
        1. Skills: Return ALL of the candidate's skills, reordered so the most relevant come first. Drop only skills that are clearly unrelated to this job.
        2. Projects: choose the projects most relevant to this job, most relevant first.
        Use each project's title exactly as written above.
        3. Bullets: for each chosen project, rewrite its bullets to highlight what matters for this job.

        Strict rules:
        - Use ONLY skills, tools, technologies and facts that appear above. Never add new ones.
        - Never invent numbers, results, users, or impact that are not in the original bullets.
        - Keep each bullet to one line, starting with a strong action verb.
        - Keep at most 3 bullets per project, most relevant first.
        - Keep every concrete detail from each original bullet: numbers, tool names, endpoints. Don't add phrases like 'showcasing expertise'.
        - Keep each bullet's tense. Don't turn ongoing work into finished work.
    '''
    res=structured_model.invoke(prompt)

    return res.model_dump()

def validate(tailored,resume_json,fill_missing=True):
    skillset=[]
    original_skills=resume_json['skills']
    for skill in original_skills:
        skillset.append(skill.strip().lower())

    tailoredskills=tailored['skills']
    removedskill=[]
    kept_skills=[]
    for skill in tailoredskills:
        if skill.strip().lower() not in skillset:
            removedskill.append(skill)
        else:
            kept_skills.append(skill)

    projects=resume_json['projects']

    titleset=[]
    for project in projects:
        titleset.append(project['title'])

    removedproject=[]
    kept_projects=[]
    tailoredpro=tailored['projects']
    for pro in tailoredpro:
        if pro['title'] not in titleset:
            removedproject.append(pro['title'])
        else:
            kept_projects.append(pro)

    removed={'skills':removedskill,'projects':removedproject}

    if fill_missing:
        keptskillset=set()
        for s in kept_skills:
            keptskillset.add(s.strip().lower())
        for skill in original_skills:
            if skill.strip().lower() not in keptskillset:
                kept_skills.append(skill)

    return {'skills': kept_skills, 'projects': kept_projects},removed

def build_final(cleaned,resume_json):
    resume_json_copy=copy.deepcopy(resume_json)
    resume_json_copy['skills']=cleaned['skills']
    projects=[]
    originals = {p['title']: p for p in resume_json['projects']}
    for pro in cleaned['projects']:
        original=originals[pro['title']]
        prodict={
            'title':pro['title'],
            'techstack':original['techstack'],
            'bullets':pro['bullets'][:3]
        }
        projects.append(prodict)

    resume_json_copy['projects']=projects
    return resume_json_copy
    
def apply_edit(final_resume,resume_json,edit_text):
    current_skills=", ".join(final_resume['skills'])
    projects=[]
    for project in final_resume['projects']:
        tech=", ".join(project['techstack'])
        lines = [f"Title: {project['title']}", f"Tech: {tech}"]
        lines += [f"- {b}" for b in project['bullets']]
        projects.append("\n".join(lines))

    current_projects_text="\n\n".join(projects)
    original_skills = ", ".join(resume_json['skills'])

    projects=[]
    for project in resume_json['projects']:
        tech=", ".join(project['techstack'])
        lines = [f"Title: {project['title']}", f"Tech: {tech}"]
        lines += [f"- {b}" for b in project['bullets']]
        projects.append("\n".join(lines))

    original_projects_text="\n\n".join(projects)

    prompt = f'''
        You are editing a candidate's tailored resume based on their instruction.

        Current tailored resume:
        Skills: {current_skills}

        Projects:
        {current_projects_text}

        Candidate's real facts (the ONLY facts you may use):
        Skills: {original_skills}

        Projects:
        {original_projects_text}

        Instruction from the candidate:
        "{edit_text}"

        Your task:
        Apply the instruction to the current tailored resume and return the full updated skills and projects.

        Strict rules:
        - Change ONLY what the instruction asks for. Keep every other skill, project and bullet exactly as it is, word for word.
        - Use ONLY skills, tools, technologies and facts from the candidate's real facts above. Never add new ones.
        - If the instruction asks to add something that is not in the real facts, ignore that part.
        - Never invent numbers, results, users, or impact.
        - Keep each bullet's tense. Don't turn ongoing work into finished work.
        - Keep at most 3 bullets per project.
        - Use each project's title exactly as written above.
    '''
    res=structured_model.invoke(prompt)
    return res.model_dump()


if __name__=="__main__":
    import json

    with open("resume.json",encoding='utf-8') as f:
        resume_json=json.load(f)
    job = {
    'id': '3350484',
    'source': 'internshala',
    'title': 'Machine Learning',
    'company': 'Evolvra',
    'location': ['Work from home'],
    'stipend': '₹ 12,000 - 25,000 /month',
    'link': 'https://internshala.com/internship/detail/work-from-home-machine-learning-internship-at-evolvra1796878773',
    'type': 'internship',
    'skills': ['Python', 'Data Analytics', 'Machine Learning', 'Data Science',
                'Natural Language Processing (NLP)', 'Deep Learning', 'Artificial intelligence'],
    }

    res=tailor(job,resume_json)
    cleaned, removed = validate(res, resume_json)
    final = build_final(cleaned, resume_json)
    path=make_docx(final,f"{job['source']}_{job['id']}")
    caption=f"Tailored for {job['title']} @ {job['company']}"
    send_document(path,caption)
    # print(json.dumps(final, indent=2, ensure_ascii=False))
    # print(final['skills'] == resume_json['skills'])
    # print(resume_json['skills'])
    

