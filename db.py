import sqlite3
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
            first_seen TEXT NOT NULL DEFAULT CURRENT_DATE     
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


def save_jobs(jobs,source='internshala'):
    conn=get_conn()
    sql='''INSERT OR IGNORE INTO jobs(id,source,title,company,link)
            VALUES(?,?,?,?,?)'''
    rows=[
        (f"{source}:{job['id']}",source,job['title'],job['company'],job['link'])
        for job in jobs
    ]
    conn.executemany(sql,rows)
    conn.commit()
    conn.close()
 
if __name__=='__main__':
    init_db()
    save_jobs([{'id':'1','title':'Software Engineer','company':'ABC Corp','link':'https://example.com/job/1'}])
    save_jobs([{'id':'2','title':'Data Scientist','company':'XYZ Inc','link':'https://example.com/job/2'}])
    print(get_seen_jobs())
