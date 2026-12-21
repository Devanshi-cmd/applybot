from pydantic import BaseModel
import ChatOpenAI

class TailoredProject(BaseModel):
    title:str
    bullets:list[str]

class TailoredResume(BaseModel):
    skills:list[str]
    projects:list[TailoredProject]


def tailor(job,resume_json):
    job_title=job['title']
    job_skills=", ".join(job['skills'])
    original_skills=", ".join(resume_json['skills'])
    projects=[]
    for project in resume_json['projects']:
        title=project['title']
        tech=project['techstack']
        prodisc=title+" "+tech
        projects.append(prodisc)

    projects_text=", ".join(projects)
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
    model=ChatOpenAI('Gpt 6 Luna')
    structured_model=model.with_structured_output(TailoredResume)
    res=structured_model.invoke(prompt)

