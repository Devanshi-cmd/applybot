import sqlite3
DB_PATH = "jobs.db"  

def get_conn():
    conn=sqlite3.connect(DB_PATH) 
    return conn
 
def init_db():
    #create a table
    conn=get_conn()
    sql1='''ALTER TABLE jobs ADD COLUMN score INTEGER 
        '''
    sql2='''ALTER TABLE jobs ADD COLUMN data TEXT'''
    conn.execute(sql1)
    conn.execute(sql2)
    conn.commit()
    conn.close()

if __name__=='__main__':
    init_db()