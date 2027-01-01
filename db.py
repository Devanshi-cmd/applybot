import sqlite3
import json
import re
DB_PATH = "jobs.db"  

def get_conn():
    conn=sqlite3.connect(DB_PATH) 
    return conn
 
def init_db():
    #create a table
    conn=get_conn()
    sql='''CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY,
            source  TEXT NOT NULL ,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            link TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'new',
            first_seen TEXT NOT NULL DEFAULT CURRENT_DATE,
            score INTEGER ,
            data TEXT
        )'''
  
    conn.execute(sql)
    conn.commit()
    conn.close()

def get_seen_jobs():
    conn=get_conn()
    sql='''SELECT id FROM jobs'''
    cursor=conn.execute(sql)
    #res is fine, but cursor is the usual name for what execute returns.
    rows=cursor.fetchall()
    conn.close()
    return {job[0] for job in rows}


def save_jobs(jobs):
    conn=get_conn()
    sql='''INSERT OR IGNORE INTO jobs(id,source,title,company,link,data)
            VALUES(?,?,?,?,?,?)'''
    rows=[
        (f"{job['source']}:{job['id']}",job['source'],job['title'],job['company'],job['link'],json.dumps(job,ensure_ascii=False))
        for job in jobs
    ]
    conn.executemany(sql,rows)
    conn.commit()
    conn.close()

def update_scores(jobs):
    conn=get_conn()
    sql='''
        UPDATE jobs SET score=? , data=? WHERE id=?
        '''
    rows=[
        (job['score'],json.dumps(job,ensure_ascii=False),f"{job['source']}:{job['id']}")
        for job in jobs
    ]
    conn.executemany(sql,rows)
    conn.commit()
    conn.close()

def get_job(key):
    conn=get_conn()
    sql='''
        SELECT data FROM jobs WHERE id=? 
        '''

    cursor=conn.execute(sql, (key,))
    row=cursor.fetchone()
    conn.close()
    if row is None or row[0] is None:
        return None
    return json.loads(row[0])

def set_status(key,status):
    conn=get_conn()
    sql='''
        UPDATE jobs SET status = ? WHERE id = ?
        '''
    cursor=conn.execute(sql,(status,key))
    conn.commit()
    conn.close()

def normalize(text):
    text=text.lower()
    pattern=r"[^a-z0-9 ]"
    re.sub(pattern," ",text)
    words=text.split()
    

if __name__=='__main__':
    init_db()
    # save_jobs([{'id':'1','title':'Software Engineer','company':'ABC Corp','link':'https://example.com/job/1'}])
    # save_jobs([{'id':'2','title':'Data Scientist','company':'XYZ Inc','link':'https://example.com/job/2'}])
    # print(get_seen_jobs())
    print(get_job("internshala:3356811"))
    print(get_job("internshala:fake"))
    set_status("internshala:3356811", "approved")
