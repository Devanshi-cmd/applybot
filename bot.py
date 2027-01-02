import os
import requests
from dotenv import load_dotenv
import time
from notify import send_message,send_document
from db import get_job
from tailor import tailor,validate,build_final
from resume_docx import make_docx
from approval import graph
from langgraph.types import Command
from approval import graph

load_dotenv()
TOKEN=os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID=os.getenv("TELEGRAM_CHAT_ID")
import json
with open("resume.json",encoding='utf-8') as f:
    resume_json=json.load(f)

def get_updates(offset):
    try:
        url=f"https://api.telegram.org/bot{TOKEN}/getUpdates"
        response=requests.get(url,params={"offset":offset,"timeout":30},timeout=35)
        ans=response.json()['result']
    
        return ans
    except Exception:
        time.sleep(5)
    return[]

def answer_callback(callback_id,text):
    url= f"https://api.telegram.org/bot{TOKEN}/answerCallbackQuery"
    payload={
        'callback_query_id':callback_id,
        'text':text
    }
    response=requests.post(url,json=payload,timeout=10)

def handle_tailor(key):
    job = get_job(key)
    if job is None:
        send_message("Details not available for this job")
        return

    res = tailor(job, resume_json)
    cleaned, removed = validate(res, resume_json)
    final = build_final(cleaned, resume_json)
    path = make_docx(final, f"{job['source']}_{job['id']}")
    caption = f"Tailored for {job['title']} @ {job['company']}"
    send_document(path, caption)

    if removed['skills']:
        send_message("Removed invented skills: " + ", ".join(removed['skills']))


if __name__ == "__main__":
    offset = 0
    waiting_for_edit = None
    while True:
        letters = get_updates(offset)
        for letter in letters:
            offset = letter['update_id'] + 1

            # --- typed messages (edit text) ---
            if "message" in letter:
                if str(letter["message"]["from"]["id"]) != CHAT_ID:
                    continue
                if waiting_for_edit is None:
                    continue
                text = letter["message"].get("text")
                if not text:
                    continue
                config = {'configurable': {'thread_id': waiting_for_edit}}
                try:
                    graph.invoke(Command(resume={"action": "edit", "text": text}), config)
                except Exception as e:
                    send_message(f"Edit failed: {e}")
                waiting_for_edit = None
                continue

            # --- button taps ---
            if 'callback_query' not in letter:
                continue
            cq = letter['callback_query']
            if str(cq["from"]["id"]) != CHAT_ID:
                continue
            answer_callback(cq['id'], "Working on it ⏳")
            action, key = cq['data'].split(":", 1)
            config = {'configurable': {'thread_id': key}}

            state=graph.get_state(config)

            if action == "tailor":
                try:
                    job = get_job(key)
                    if not job:
                        send_message("Details not available")
                        continue
                    graph.invoke({'job': job, 'resume_json': resume_json}, config)
                except Exception as e:
                    send_message(f"Tailoring failed: {e}")

            elif action == 'approve':
                if not state.next:
                    send_message("This job is already done ")
                    continue
                try:
                    graph.invoke(Command(resume={'action': 'approve'}), config)
                except Exception as e:
                    send_message(f"Approval failed: {e}")
            elif action == 'edit':
                if not state.next:
                    send_message("This job is already done ")
                    continue
                waiting_for_edit = key
                send_message("✏️ Send your change as a message")