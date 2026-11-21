import sys, sqlite3, json
from pathlib import Path

DB_PATH = Path(r"C:\Users\Hamza\Desktop\FYP\artifacts\neuroproctor_persistent.db")

def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "query"
    sql = sys.stdin.read()
    conn = sqlite3.connect(str(DB_PATH))
    c = conn.cursor()
    c.execute(sql)
    if action == "exec":
        conn.commit()
        conn.close()
        print("OK")
    else:
        rows = c.fetchall()
        conn.close()
        print(json.dumps(rows))

if __name__ == "__main__":
    main()
