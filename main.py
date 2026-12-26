import time
from langgraph.graph import StateGraph,START,END
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from typing import TypedDict,Annotated
import operator
import pdfplumber
from pydantic import BaseModel
from scrapers.internshala import scrape_internshala
from db import init_db, save_jobs,get_seen_jobs, update_scores
from filters import passes_filters 
from notify import send_message, format_job
from scrapers.linkedin import LinkedInBlocked, scrape_linkedin
LINKEDIN_QUERIES = 2   # call LinkedIn only for the first N queries

load_dotenv()
init_db()  # Initialize the database and create the jobs table if it doesn't exist

#-----------------------------------------------------deciding a class
class ApplyState(TypedDict):
    name:str
    resume_text:str
    resume_json:dict
    resume_path:str
    filters:dict
    search_queries:list[str]
    raw_jobs:list[dict]
    new_jobs:Annotated[list[dict],operator.add]
    search_attempt:int
    tried_queries: Annotated[list[str], operator.add]
    filtered_jobs:list[dict]
    scored_jobs:list[dict]

class Project(BaseModel):
    title:str
    techstack:list[str]
    bullets:list[str]

class Experience(BaseModel):
    title:str
    organisation:str
    duration:str
    bullets:list[str]

class ResumeSchema(BaseModel):
    name:str
    email:str|None
    skills:list[str]
    education:list[str]
    experience:list[Experience]
    projects:list[Project]
    achievements:list[str]
    leadership:list[Experience]

class FitScore(BaseModel):
    score:int
    reason:str  

class QueryList(BaseModel):
    queries:list[str]

#use gpt6 luna
model=ChatOpenAI(model="gpt-4o-mini", temperature=0)
structured_model=model.with_structured_output(ResumeSchema)
query_model=model.with_structured_output(QueryList)
fit_model=model.with_structured_output(FitScore)

#-----------------------------------------------defining tasks (nodes)


def parse_resume(state:ApplyState):
    #read path from the state
    resume_path=state['resume_path']
    content=""
    with pdfplumber.open(resume_path) as pdf:
        for page in pdf.pages:
            text=page.extract_text()
            if(text is not None):
                content+= text

            content+="\n"
    return {'resume_text':content}


def structure_resume(state: ApplyState):
    text=state['resume_text']
    prompt=f"read and extract these fields , do not invent anything . Here is the resume {text}"
    result=structured_model.invoke(prompt)
    return {'resume_json': result.model_dump()}


def generate_queries(state: ApplyState):
    resumecon=state['resume_json']
    job_type=state['filters']['type']

    print(state['search_attempt'])

    retry_block=""
    if state['search_attempt'] > 0:
        tried = ", ".join(state['tried_queries'])
        retry_block = f"""These queries were already tried and found too few new openings: {tried}
                     Generate completely different queries. Try broader terms, related roles, synonyms, or other skills from the resume. Do not reuse any query above."""
    
    
    prompt = f"""You are generating search queries for job portals like Internshala and LinkedIn.

            Target: {job_type} roles in Machine Learning / AI.

            Based on the candidate's resume below, return 3-5 search queries.
            Rules:
            - Each query must be 2-4 words, like what someone types into a job portal search box.
            - Return only role or skill keywords. Never include words like "internship", "intern", "job" or "role".
            - Plain words only: no symbols such as /, (, ) or &.
            - Focus on ML/AI roles that match the candidate's actual skills and projects.
            - Do not include locations, stipend, or company names.
            - Do not repeat the same idea in different words.
            {retry_block}
            Resume:
            {resumecon}"""

    result = query_model.invoke(prompt)
    print(result.queries)
    return {'search_queries': result.queries,'search_attempt':state['search_attempt']+1,'tried_queries':result.queries}

def search_jobs(state:ApplyState):
    queries=state['search_queries']
    job_type=state['filters']['type']
    related_jobs=[]
    linkedin_ok = True
    for i,query in enumerate(queries):
        try:
            related_jobs.extend(scrape_internshala(query,job_type))
        except Exception as e:
            print(f"Internshala Query {query} failed due to {e}")
        time.sleep(1)  # Sleep for 1 second between queries to avoid overwhelming the server
        if linkedin_ok and i < LINKEDIN_QUERIES:
            try:
                related_jobs.extend(scrape_linkedin(query,job_type))
            except LinkedInBlocked as e:
                print(f"LinkedIn blocked , skipping it for this run: {e}")
                linkedin_ok=False
            except Exception as e:
                print(f"LinkedIn Query {query} failed due to {e}")
            

    return {'raw_jobs':related_jobs}

def dedupe(state:ApplyState):
    seen=get_seen_jobs()
    new_jobs=[]
    added=set()
    for job in state['raw_jobs']:
        key=f"{job['source']}:{job['id']}"
        if key in seen or key in added:
            continue
        else:
            new_jobs.append(job)
            added.add(key)
    save_jobs(new_jobs)
    return {'new_jobs':new_jobs}

def hard_filter(state:ApplyState):
    filtered_jobs=[job for job in state['new_jobs'] if passes_filters(job,state['filters']) ]
    return {'filtered_jobs':filtered_jobs}

def router_function(state:ApplyState):
    if len(state['new_jobs'])<10 and state['search_attempt']<3 :
        return "generate_queries"
    else:
        return "hard_filter"

def score_fit(state:ApplyState):
    scored_jobs=[]
    resume_skills=", ".join(state['resume_json']['skills'])
    projects=[]
    for project in state['resume_json']['projects']:
        tech_stack=", ".join(project['techstack'])
        pro_desc=project['title']+", "+tech_stack
        projects.append(pro_desc)

    projects=", ".join(projects)

    for job in state['filtered_jobs']:
       
        job_skills=", ".join(job['skills'])
        prompt=f'''You are scoring how well a job matches a candidate's resume.

                Job:
                - Title: {job['title']}
                - Skills required: {job_skills}

                Candidate:
                - Skills: {resume_skills}
                - Projects: {projects}

                Scoring rubric:
                - 80-100: the role's main area matches the candidate's core skills AND at least one project
                - 50-79: partial match; some key skills match, but the role's main area is not the candidate's focus
                - 0-49: different field, or mostly non-technical skills (sales, HR, MS-Office only)

                Ignore generic skills like "English Proficiency" or "MS-Excel" when judging the match.
                Return a score from 0 to 100 and one short sentence explaining the main reason.
                - The candidate is a student. If the title says Senior, Lead, Manager, Principal,
                 Vice President or asks for years of experience, score below 40.'''

        result=fit_model.invoke(prompt)
        score=result.score
        reason=result.reason
        if score>=80:
            label='strong'
        elif score>=50:
            label='okay'
        else:
            label='weak'

        fit_job_dict={**job,'score':score,'label':label,'reason':reason}
        scored_jobs.append(fit_job_dict)

    scored=sorted(scored_jobs,key=lambda j:j['score'],reverse=True)
    update_scores(scored)
    return {'scored_jobs':scored}


def notify_telegram(state:ApplyState):
    foundjobs=[]
    for job in state['scored_jobs']:
        if job['score']>=50:    
            foundjobs.append(job)

    if not foundjobs:
        send_message("No new jobs found.")
    else:
        send_message(f"Found {len(foundjobs)} new jobs.")
        for job in foundjobs:      
            try:
                key = f"{job['source']}:{job['id']}"
                buttons = [[{"text": "Tailor this ✍️", "callback_data": f"tailor:{key}"}]]
                message=format_job(job)
                send_message(message,silent=True, buttons=buttons)
                time.sleep(1)
            except Exception as e:
                print(f"Failed to send message for job {job['title']} due to {e}")

    return {}       
        

#-----------------------------------------------------make a graph object
graph=StateGraph(ApplyState)


#-----------------------------------------------------adding nodes to the graph  
graph.add_node('parse_resume',parse_resume)
graph.add_node('structure_resume',structure_resume)
graph.add_node('generate_queries',generate_queries)
graph.add_node('search_jobs',search_jobs)
graph.add_node('dedupe',dedupe)
graph.add_node('hard_filter',hard_filter)
graph.add_node('score_fit',score_fit)
graph.add_node('notify_telegram',notify_telegram)

#adding edges to the graph

graph.add_edge(START,'parse_resume')
graph.add_edge('parse_resume','structure_resume')
graph.add_edge('structure_resume','generate_queries')
graph.add_edge('generate_queries','search_jobs')
graph.add_edge('search_jobs','dedupe')
graph.add_conditional_edges('dedupe',router_function)
graph.add_edge('hard_filter','score_fit')
graph.add_edge('score_fit','notify_telegram')
graph.add_edge('notify_telegram',END)

#compiling 

workflow=graph.compile()

#executing 
# initial_state={
#     'name':'devdi'
# }

initial_state={
    'resume_path' : '/Users/devanshi/projects/applybot/Devanshi_Tiwari_Resume_202411034.pdf',
    'filters':{'location':"Noida",'stipend':10000,"type":"internship"},
    'search_attempt':0 ,
    'tried_queries':[]
}

res=workflow.invoke(initial_state)

# print(res['search_queries'])
# print(len(res['raw_jobs']))

# unique_ids=set()
# for job in res['raw_jobs']:
#     unique_ids.add(job['id'])

# print(len(unique_ids))
print(len(res['new_jobs']))
print(len(res['filtered_jobs']))
for j in res['scored_jobs']:
    print(f"{j['score']} | {j['label']} | {j['title']} | {j['reason']}")


import json
with open("resume.json", "w", encoding="utf-8") as f:
    json.dump(res['resume_json'], f, indent=2, ensure_ascii=False)
