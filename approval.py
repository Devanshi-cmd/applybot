from typing import TypedDict
from resume_docx import make_docx
from tailor import tailor,validate,build_final,apply_edit
from notify import send_document,send_message
from langgraph.types import interrupt
import html
from db import set_status
from langgraph.graph import StateGraph,START,END
from langgraph.checkpoint.sqlite import SqliteSaver
import sqlite3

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
    decision=answer['action']
    return {'decision': answer['action'],'edit_text': answer.get('text', '')}

def router(state:ApprovalState):
    if(state['decision']=='approve'):
        return "done_node"
    elif state['decision']=='edit' and state['edit_count']<3:
        return "edit_node"
    else:
        return "done_node"

def edit_node(state:ApprovalState):
    job=state['job']
    res=apply_edit(state['final_resume'],state['resume_json'],state['edit_text'])
    cleaned, removed = validate(res, state['resume_json'],fill_missing=False)
    final = build_final(cleaned, state['resume_json'])
    path=make_docx(final,f"{job['source']}_{job['id']}")
    return {'removed':removed,'path':path,'final_resume':final,'edit_count':state['edit_count']+1}

def done_node(state:ApprovalState):
    job=state['job']
    key=f"{job['source']}:{job['id']}"
    title=html.escape(job['title'])
    company=html.escape(job['company'])

    msg=f"Approved <b>{title}</b>@{company}\n<a href='{job['link']}'>Apply here</a>"
    if state['decision']=='edit':
        msg="Edit limit reached,using the latest version.\n"+msg

    set_status(key,'approved')
    send_message(msg)
    return {}

builder=StateGraph(ApprovalState)

builder.add_node('tailor_node',tailor_node)
builder.add_node('send_node',send_node)
builder.add_node('wait_node',wait_node)
builder.add_node('edit_node',edit_node)
builder.add_node('done_node',done_node)

builder.add_edge(START,'tailor_node')
builder.add_edge('tailor_node','send_node')
builder.add_edge('send_node','wait_node')
builder.add_conditional_edges('wait_node',router)
builder.add_edge('edit_node','send_node')
builder.add_edge('done_node',END)

conn=sqlite3.connect('checkpoints.db',check_same_thread=False)
graph=builder.compile(checkpointer=SqliteSaver(conn))
