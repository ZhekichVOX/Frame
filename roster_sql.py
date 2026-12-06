"""PR7: relational storage and parameterized reads for the Frame roster."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

from models import Group, Student, Subgroup
from storage import DATA_DIR, load_json

DATABASE = DATA_DIR / "frame-pr7.sqlite3"
SCHEMA = """
CREATE TABLE IF NOT EXISTS roster_group (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
    course INTEGER NOT NULL CHECK (course BETWEEN 1 AND 6)
);
CREATE TABLE IF NOT EXISTS roster_student (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL,
    group_id INTEGER NOT NULL REFERENCES roster_group(id),
    UNIQUE (group_id, name)
);
CREATE TABLE IF NOT EXISTS roster_subgroup (
    id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL REFERENCES roster_group(id),
    number INTEGER NOT NULL CHECK (number > 0),
    UNIQUE (group_id, number)
);
CREATE TABLE IF NOT EXISTS roster_membership (
    subgroup_id INTEGER NOT NULL REFERENCES roster_subgroup(id),
    student_id INTEGER NOT NULL UNIQUE REFERENCES roster_student(id),
    PRIMARY KEY (subgroup_id, student_id)
);
"""


def connect(path):
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("fold", 1, str.casefold)
    conn.row_factory = sqlite3.Row
    return conn


def import_json(directory=DATA_DIR, database=DATABASE):
    groups, students, subgroups = [
        load_json(directory / f"{stem}.json")
        for stem in ("groups", "students", "subgroups")
    ]
    group_of_student = {row["id"]: row["group_id"] for row in students}
    membership = []
    for row in subgroups:
        for student_id in row["student_ids"]:
            if group_of_student.get(student_id) != row["group_id"]:
                raise ValueError(f"Студент {student_id} не входит в группу подгруппы.")
            membership.append((row["id"], student_id))
    with closing(connect(database)) as conn:
        conn.executescript(SCHEMA)
        with conn:
            conn.executemany("INSERT INTO roster_group VALUES (:id,:name,:course)", groups)
            conn.executemany("INSERT INTO roster_student VALUES (:id,:name,:group_id)", students)
            conn.executemany("INSERT INTO roster_subgroup VALUES (:id,:group_id,:number)", subgroups)
            conn.executemany("INSERT INTO roster_membership VALUES (?,?)", membership)
    return (len(groups), len(students), len(subgroups), len(membership))


def rows(query, params=()):
    if not DATABASE.is_file():
        raise FileNotFoundError("Создайте базу: python roster_sql.py")
    with closing(connect(DATABASE)) as conn:
        return conn.execute(query, params).fetchall()


def groups():
    return [Group.from_data(row) for row in rows(
        "SELECT id, name, course FROM roster_group ORDER BY course, name, id"
    )]


def group_detail(pk):
    matches = rows("SELECT id,name,course FROM roster_group WHERE id = ?", (pk,))
    return Group.from_data(matches[0]) if matches else None


def group_data(course=None, query="", minimum=0):
    return rows(
        """SELECT g.id, g.name, g.course, COUNT(DISTINCT s.id) AS students_count,
                  COUNT(DISTINCT sg.id) AS subgroup_count
           FROM roster_group g LEFT JOIN roster_student s ON s.group_id=g.id
           LEFT JOIN roster_subgroup sg ON sg.group_id=g.id
           WHERE (? IS NULL OR g.course=?) AND instr(fold(g.name), fold(?)) > 0
           GROUP BY g.id, g.name, g.course
           HAVING COUNT(DISTINCT s.id) >= ? ORDER BY g.course,g.name,g.id""",
        (course, course, query, minimum),
    )


def student_data(group_id=None, query="", student_id=None):
    return rows(
        """SELECT s.id,s.name,g.id AS group_id,g.name AS group_name,g.course,
                  sg.id AS subgroup_id,sg.number
           FROM roster_student s JOIN roster_group g ON s.group_id=g.id
           LEFT JOIN roster_membership m ON m.student_id=s.id
           LEFT JOIN roster_subgroup sg ON sg.id=m.subgroup_id
           WHERE (? IS NULL OR g.id=?) AND (? IS NULL OR s.id=?)
             AND (instr(fold(s.name),fold(?)) > 0 OR instr(fold(g.name),fold(?)) > 0)
           ORDER BY g.course,g.name,s.name,s.id""",
        (group_id, group_id, student_id, student_id, query, query),
    )


def subgroup_data(group_id=None, subgroup_id=None):
    return rows(
        """SELECT sg.id,sg.number,g.id AS group_id,g.name AS group_name,g.course,
                  COUNT(m.student_id) AS size
           FROM roster_subgroup sg JOIN roster_group g ON g.id=sg.group_id
           LEFT JOIN roster_membership m ON m.subgroup_id=sg.id
           WHERE (? IS NULL OR g.id=?) AND (? IS NULL OR sg.id=?)
           GROUP BY sg.id,sg.number,g.id,g.name,g.course
           ORDER BY g.name,sg.number,sg.id""",
        (group_id, group_id, subgroup_id, subgroup_id),
    )


def members(subgroup_id):
    return rows(
        """SELECT s.id,s.name,s.group_id FROM roster_membership m
           JOIN roster_student s ON m.student_id=s.id
           WHERE m.subgroup_id=? ORDER BY s.name,s.id""",
        (subgroup_id,),
    )


def totals():
    return rows("""SELECT (SELECT COUNT(*) FROM roster_group) AS groups,
                          (SELECT COUNT(*) FROM roster_student) AS students,
                          (SELECT COUNT(*) FROM roster_subgroup) AS subgroups""")[0]


def by_course():
    return rows("""SELECT g.course, COUNT(DISTINCT g.id) AS groups, COUNT(s.id) AS students
                   FROM roster_group g LEFT JOIN roster_student s ON s.group_id=g.id
                   GROUP BY g.course ORDER BY g.course""")


def subgroup_sizes():
    return rows("""SELECT g.name, MIN(sizes.size) AS smallest, MAX(sizes.size) AS largest
                   FROM roster_group g JOIN (
                       SELECT sg.group_id,COUNT(m.student_id) AS size
                       FROM roster_subgroup sg LEFT JOIN roster_membership m ON m.subgroup_id=sg.id
                       GROUP BY sg.id,sg.group_id
                   ) sizes ON g.id=sizes.group_id GROUP BY g.id,g.name ORDER BY g.name""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Импортировать данные Frame из JSON в SQLite")
    parser.add_argument("--source", type=Path, default=DATA_DIR)
    parser.add_argument("--database", type=Path, default=DATABASE)
    args = parser.parse_args()
    print("Группы, студенты, подгруппы, участия:", import_json(args.source, args.database))

