from pydantic import BaseModel
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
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
        1. Skills: return the candidate's skills reordered so the ones most relevant to this job come first.
        You may leave out skills that are irrelevant to this job.
        2. Projects: choose the projects most relevant to this job, most relevant first.
        Use each project's title exactly as written above.
        3. Bullets: for each chosen project, rewrite its bullets to highlight what matters for this job.

        Strict rules:
        - Use ONLY skills, tools, technologies and facts that appear above. Never add new ones.
        - Never invent numbers, results, users, or impact that are not in the original bullets.
        - Keep each bullet to one line, starting with a strong action verb.
        - Keep the same number of bullets per project as the original, or fewer.
    '''
    res=structured_model.invoke(prompt)

    return res.model_dump()

def validate(tailored,resume_json):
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

    return {'skills': kept_skills, 'projects': kept_projects},removed

def build_final(cleaned,resume_json):
    resume_json_copy=copy.deepcopy(resume_json)
    resume_json_copy['skills']=cleaned['skills']
    projects=[]
    originals = {p['title']: p for p in resume_json['projects']}
    for pro in cleaned['projects']:
        prodict={
            'title':resume_json['title'],
            'techstack':", ".join(resume_json['pro']['title']['techstack'])
            'bullets':resume_json['pro']['bullets']
        }
        projects.append(prodict)
    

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
    print(json.dumps(cleaned, indent=2, ensure_ascii=False))
    print(removed)

