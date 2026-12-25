import requests
import os
from dotenv import load_dotenv
import html

load_dotenv()
TOKEN=os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID=os.getenv("TELEGRAM_CHAT_ID")

def send_message(text,silent=False,buttons=None): 
    url=f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload={
        "chat_id":CHAT_ID,
        "text":text,
        "parse_mode":"HTML",
        "disable_notification":silent,
        "link_preview_options": {"is_disabled": True}
    }
    if buttons:
        payload['reply_markup']={'inline_keyboard':buttons}
    response=requests.post(url,json=payload,timeout=10)
    ans=response.json()["ok"]
    if not ans:
        raise Exception(f"Telegram error: {response.text}")


def send_document(path,caption):
    url=f"https://api.telegram.org/bot{TOKEN}/sendDocument"
    chat_id=CHAT_ID

    with open(path,"rb") as f:
        response=requests.post(url,data={"chat_id":chat_id,"caption":caption},files={'document':f})
        ans=response.json()['ok']
        if not ans:
            raise Exception(f"Telegram error :  {response.text}")

def format_job(job):
    title = html.escape(job['title'])
    company = html.escape(job['company'])
    location=", ".join(job['location'])
    location = html.escape(location)
    reason = html.escape(job['reason'])
    score=html.escape(str(job['score']))
    label=html.escape(job['label'])
    stipend = html.escape(job['stipend'].replace(" /month", " per month"))    
    link=html.escape(job['link'])
    source=html.escape(job['source'])
    if source=="linkedin":
         return f"""<b>{title}</b>  ·  {score} {label}
{company}
📍 {location}
💰 {stipend}
💡 {reason}
<a href='{link}'>Open on LinkedIn</a>"""
    else:

        return f"""<b>{title}</b>  ·  {score} {label}
{company}
📍 {location}
💰 {stipend}
💡 {reason}
<a href='{link}'>Open on Internshala</a>"""

    
if __name__=="__main__":

    fake_job = {
    'id': '3352108',
    'title': 'Machine Learning & AI <Research>',
    'company': 'Qubixo',
    'location': ['Work from home'],
    'stipend': '₹ 12,000 - 24,000 /month',
    'link': 'https://internshala.com/internship/detail/work-from-home-machine-learning-internship-at-qubixo1797049150',
    'type': 'internship',
    'skills': ['Python', 'Machine Learning', 'Deep Learning'],
    'score': 85,
    'label': 'strong',
    'reason': 'Strong Python & ML skills; the MedRAG project fits the role.'
}
    send_message("test", buttons=[[{"text": "Tap me", "callback_data": "tailor:internshala:3356811"}]])