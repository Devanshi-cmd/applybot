from typing import TypedDict
from langgraph.types import interrupt
from langchain_core.decisions import State
from langchain_core.decisions import State
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.sqlite import sqlite3,SqliteSaver
from langgraph.types import Command

class ToyState(TypedDict):
    draft:str
    decision:str

graph=StateGraph(ToyState)

def write_draft(state:ToyState):
    return {'draft':'Tailored resume v1'}

def ask_approval(state:ToyState):
    answer=interrupt("Approve this draft?")
    return {'decision':answer}

checkpointer=SqliteSaver(sqlite3.connect("checkpoints.db",check_same_thread=False))
graph.add_node ('write_draft',write_draft)
graph.add_node ('ask_approval',ask_approval)

graph.add_edge(START,'write_draft')
graph.add_edge('write_draft','ask_approval')
graph.add_edge('ask_approval',END)

workflow=graph.compile(checkpointer=checkpointer)
config={
    "configurable":{"thread_id":"job-1"}
}
# res=workflow.invoke({},config=config)
res=workflow.invoke(Command(resume="approved"),config=config)

print(res)

