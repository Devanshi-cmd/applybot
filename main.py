from langgraph.graph import StateGraph,START,END
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from typing import TypedDict
import pdfplumber
from pydantic import BaseModel

load_dotenv()

#-----------------------------------------------------deciding a class
class ApplyState(TypedDict):
    name:str
    resume_text:str
    resume_json:dict
    resume_path:str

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



model=ChatOpenAI(model="gpt-4o-mini", temperature=0)
structured_model=model.with_structured_output(ResumeSchema)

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


#-----------------------------------------------------make a graph object
graph=StateGraph(ApplyState)


#-----------------------------------------------------adding nodes to the graph  
graph.add_node('parse_resume',parse_resume)
graph.add_node('structure_resume',structure_resume)

#adding edges to the graph

graph.add_edge(START,'parse_resume')
graph.add_edge('parse_resume','structure_resume')
graph.add_edge('structure_resume',END)

#compiling 

workflow=graph.compile()

#executing 
# initial_state={
#     'name':'devdi'
# }

initial_state={
    'resume_path' : '/Users/devanshi/projects/applybot/Devanshi_Tiwari_Resume_202411034.pdf'
}

res=workflow.invoke(initial_state)
print(res)
