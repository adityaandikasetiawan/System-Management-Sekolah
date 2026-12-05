import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from academic_roster import historical_class


def test_historical_roster_date_boundaries_and_exit():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE academic_membership_history(id INTEGER PRIMARY KEY, student_id INTEGER, school_year TEXT, class_id INTEGER, action TEXT, at TEXT, effective_date TEXT)')
    def event(cls, action, at, student=1, year='2026/2027'):
        c.execute('INSERT INTO academic_membership_history(student_id,school_year,class_id,action,at) VALUES(?,?,?,?,?)',(student,year,cls,action,at))
    event(10,'enroll','2026-07-01 00:00:00')
    event(10,'leave','2026-09-10 17:30:00')
    event(11,'move','2026-09-10 17:30:00')
    event(11,'graduate','2027-06-20 00:00:00')
    event(99,'enroll','2026-07-01 00:00:00',student=2)
    assert historical_class(c,1,'2026/2027','2026-06-30') is None
    assert historical_class(c,1,'2026/2027','2026-09-10')==10
    assert historical_class(c,1,'2026/2027','2026-09-11')==11
    assert historical_class(c,1,'2026/2027','2027-06-20') is None
    assert historical_class(c,1,'2025/2026','2026-09-10') is None
    assert historical_class(c,2,'2026/2027','2026-09-10')==99
    assert historical_class(c,1,'2026/2027','2026-06-30',legacy_initial=True)==10
    c.execute("UPDATE academic_membership_history SET effective_date='2026-07-01' WHERE id=1")
    assert historical_class(c,1,'2026/2027','2026-06-30',legacy_initial=True) is None
