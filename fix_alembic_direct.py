import psycopg2

try:
    conn = psycopg2.connect(
        dbname="primedBDD",
        user="postgres",
        password="admin",
        host="localhost",
        port="5432"
    )
    cur = conn.cursor()
    
    cur.execute("DELETE FROM alembic_version;")
    cur.execute("INSERT INTO alembic_version (version_num) VALUES ('a9e10e1d1945');")
    conn.commit()
    
    print("Successfully reset alembic_version to a9e10e1d1945")
    
    cur.close()
    conn.close()
except Exception as e:
    print(f"Error: {e}")
