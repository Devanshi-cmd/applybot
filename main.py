from langgraph.graph import StateGraph,START,END
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from typing import TypedDict
import pdfplumber
from pydantic import BaseModel
from scrapers.internshala import scrape_internshala

load_dotenv()

#-----------------------------------------------------deciding a class
class ApplyState(TypedDict):
    name:str
    resume_text:str
    resume_json:dict
    resume_path:str
    filters:dict
    search_queries:list[str]
    raw_jobs:list[dict]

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
   

class QueryList(BaseModel):
    queries:list[str]
#use gpt6 luna
model=ChatOpenAI(model="gpt-4o-mini", temperature=0)
structured_model=model.with_structured_output(ResumeSchema)
query_model=model.with_structured_output(QueryList)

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

    prompt = f"""You are generating search queries for job portals like Internshala and LinkedIn.

            Target: {job_type} roles in Machine Learning / AI.

            Based on the candidate's resume below, return 3-5 search queries.
            Rules:
            - Each query must be 2-4 words, like what someone types into a job portal search box.
            - Focus on ML/AI roles that match the candidate's actual skills and projects.
            - Do not include locations, stipend, or company names.
            - Do not repeat the same idea in different words.
            Return only role or skill keywords. Never include words like "internship", "intern", "job" or "role".
            Plain words only: no symbols such as /, (, ) or &.

            Resume:
            {resumecon}"""

    result = query_model.invoke(prompt)
    return {'search_queries': result.queries}

def search_jobs(state:ApplyState):
    queries=state['search_queries']
    job_type=state['filters']['type']
    related_jobs=[]
    for query in queries:
        try:
            results=scrape_internshala(query,job_type)
            related_jobs.extend(results)
        except Exception as e:
            print(f"Query {query} failed due to {e}")

    return {'raw_jobs':related_jobs}


#-----------------------------------------------------make a graph object
graph=StateGraph(ApplyState)


#-----------------------------------------------------adding nodes to the graph  
graph.add_node('parse_resume',parse_resume)
graph.add_node('structure_resume',structure_resume)
graph.add_node('generate_queries',generate_queries)
graph.add_node('search_jobs',search_jobs)

#adding edges to the graph

graph.add_edge(START,'parse_resume')
graph.add_edge('parse_resume','structure_resume')
graph.add_edge('structure_resume','generate_queries')
graph.add_edge('generate_queries','search_jobs')
graph.add_edge('search_jobs',END)


#compiling 

workflow=graph.compile()

#executing 
# initial_state={
#     'name':'devdi'
# }

initial_state={
    'resume_path' : '/Users/devanshi/projects/applybot/Devanshi_Tiwari_Resume_202411034.pdf',
    'filters':{'location':"Noida",'stipend':40000,"type":"internship"}
}

res=workflow.invoke(initial_state)

print(res['search_queries'])
print(len(res['raw_jobs']))

unique_ids=set()
for job in res['raw_jobs']:
    unique_ids.add(job['id'])

print(len(unique_ids))

