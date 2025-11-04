import os
import datetime as dt
from typing import List, Dict, Optional

import psycopg2
import psycopg2.extras
from psycopg2 import errors
from dotenv import load_dotenv

load_dotenv()
DB_URL = os.getenv("DATABASE_URL", "")

def get_conn():
    if not DB_URL:
        raise RuntimeError("DATABASE_URL is not set. Put it in the .env")
    return psycopg2.connect(DB_URL, connect_timeout=5)

def init_database():
    ddl = """
    CREATE TABLE IF NOT EXISTS students (
        student_id SERIAL PRIMARY KEY,
        first_name TEXT NOT NULL,
        last_name  TEXT NOT NULL,
        email      TEXT NOT NULL UNIQUE,
        enrollment_date DATE
    );
    """
    seed = """
    INSERT INTO students (first_name, last_name, email, enrollment_date) VALUES
      ('John', 'Doe', 'john.doe@example.com', '2023-09-01'),
      ('Jane', 'Smith', 'jane.smith@example.com', '2023-09-01'),
      ('Jim', 'Beam',  'jim.beam@example.com',  '2023-09-02')
    ON CONFLICT (email) DO NOTHING;
    """
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(ddl)
        cur.execute(seed)


def getAllStudents() -> List[Dict]:
    """Retrieves all student records."""
    with get_conn() as conn, conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute("""
            SELECT student_id, first_name, last_name, email, enrollment_date
            FROM students
            ORDER BY student_id;
        """)
        rows = cur.fetchall()
        for r in rows:
            if r["enrollment_date"]:
                r["enrollment_date"] = r["enrollment_date"].isoformat()
        return [dict(r) for r in rows]

def addStudent(first_name: str, last_name: str, email: str, enrollment_date: Optional[str]) -> int:
    """
    Inserts a new student. enrollment_date may be 'YYYY-MM-DD' or None.
    Returns the new student_id.
    """
    date_val = None
    if enrollment_date:
        date_val = dt.date.fromisoformat(enrollment_date)

    sql = """
        INSERT INTO students (first_name, last_name, email, enrollment_date)
        VALUES (%s, %s, %s, %s)
        RETURNING student_id;
    """
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (first_name, last_name, email, date_val))
        new_id = cur.fetchone()[0]
        return new_id

def updateStudentEmail(student_id: int, new_email: str) -> bool:
    """Updates a student's email. Returns True if a row was updated."""
    sql = "UPDATE students SET email = %s WHERE student_id = %s;"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (new_email, student_id))
        return cur.rowcount == 1

def deleteStudent(student_id: int) -> bool:
    """Deletes a student by id. Returns True if a row was deleted."""
    sql = "DELETE FROM students WHERE student_id = %s;"
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, (student_id,))
        return cur.rowcount == 1


def print_menu():
    print("\n==== Students Menu ====")
    print("1) Get all students")
    print("2) Add a student")
    print("3) Update a student's email")
    print("4) Delete a student")
    print("5) Exit")

def print_students(rows: List[Dict]):
    if not rows:
        print("(no rows)")
        return
    for r in rows:
        print(f"[{r['student_id']}] {r['first_name']} {r['last_name']}  "
              f"<{r['email']}>  "
              f"enrolled: {r['enrollment_date'] or '-'}")

def prompt_date(msg: str) -> Optional[str]:
    raw = input(msg).strip()
    if raw == "":
        return None
    try:
        dt.date.fromisoformat(raw)  # validate
        return raw
    except ValueError:
        print("Invalid date format. Use YYYY-MM-DD or leave blank.")
        return prompt_date(msg)

# ---------- Interactive CLI ----------

if __name__ == "__main__":
    try:
        init_database()
        print("Database ready.")
    except Exception as e:
        print("Failed to initialize database:", e)
        raise

    while True:
        print_menu()
        choice = input("Choose an option (1-5): ").strip()

        if choice == "1":
            try:
                rows = getAllStudents()
                print_students(rows)
            except Exception as e:
                print("Error fetching students:", e)

        elif choice == "2":
            try:
                first = input("First name: ").strip()
                last  = input("Last name: ").strip()
                email = input("Email: ").strip()
                enroll = prompt_date("Enrollment date (YYYY-MM-DD, blank for NULL): ")
                new_id = addStudent(first, last, email, enroll)
                print(f"Inserted student_id: {new_id}")
            except errors.UniqueViolation:
                print("Error: that email already exists.")
            except Exception as e:
                # psycopg2 wraps errors; UniqueViolation may appear as IntegrityError with pgcode 23505.
                if getattr(e, "pgcode", None) == "23505":
                    print("Error: that email already exists.")
                else:
                    print("Error adding student:", e)

        elif choice == "3":
            try:
                sid_raw = input("Student ID to update: ").strip()
                sid = int(sid_raw)
                new_email = input("New email: ").strip()
                ok = updateStudentEmail(sid, new_email)
                print("Updated." if ok else "No student found with that ID.")
            except ValueError:
                print("Student ID must be an integer.")
            except errors.UniqueViolation:
                print("Error: that email already exists.")
            except Exception as e:
                if getattr(e, "pgcode", None) == "23505":
                    print("Error: that email already exists.")
                else:
                    print("Error updating student:", e)

        elif choice == "4":
            try:
                sid_raw = input("Student ID to delete: ").strip()
                sid = int(sid_raw)
                confirm = input(f"Type 'yes' to delete student {sid}: ").strip().lower()
                if confirm == "yes":
                    ok = deleteStudent(sid)
                    print("Deleted." if ok else "No student found with that ID.")
                else:
                    print("Cancelled.")
            except ValueError:
                print("Student ID must be an integer.")
            except Exception as e:
                print("Error deleting student:", e)

        elif choice == "5":
            break

        else:
            print("Invalid choice. Enter 1–5.")
