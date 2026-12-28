from typing import TypedDict
from resume_docx import make_docx
from tailor import tailor,validate,build_final
from notify import send_document,send_message
from langgraph.types import interrupt

class ApprovalState(TypedDict):
    resume_json:dict
    job:dict
    final_resume:dict
    path:str
    edit_text:str
    removed:dict
    decision:str
    edit_count:int


def tailor_node(state:ApprovalState):
    job=state['job']
    tailored=tailor(state['job'],state['resume_json'])
    cleaned,removed=validate(tailored,state['resume_json'])
    final_res=build_final(cleaned,state['resume_json'])
    path=make_docx(final_res,f"{job['source']}_{job['id']}")

    return {'final_resume':final_res,'path':path,'removed':removed,'edit_count':0}

def send_node(state:ApprovalState):
    job=state['job']
    key=f"{job['source']}:{job['id']}"
    a={'text':'Approve','callback_data':f"approve:{key}"}
    b={'text':'Edit','callback_data':f"edit:{key}"}
    buttons=[[a,b]]
    caption=f"Review : {job['title']} @ {job['company']}"

    send_document(state['path'],caption,buttons)
    removed=state['removed']['skills']
    if removed:
        send_message("Removed invented skills: " + ", ".join(removed))
    return {}

def wait_node(state:ApprovalState):
    answer=interrupt("Approve or edit?")
    