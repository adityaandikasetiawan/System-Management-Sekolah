"""Resolve historical roster from recorded membership events, not current class.

Legacy initial enrollment has no verified effective date. Do not infer attendance
before a recorded first enrollment unless compatibility is explicitly requested.
"""
from datetime import date


def historical_class(conn, student_id, school_year, day, *, legacy_initial=False):
    """Return class ID on a calendar date, or None for absent/unknown membership.

    Changes take effect at the start of the recorded Jakarta calendar day.
    If multiple events share a day, the last recorded event is authoritative.
    """
    day = date.fromisoformat(day).isoformat() if isinstance(day, str) else day.isoformat()
    rows = conn.execute('''SELECT class_id, action, effective_date, COALESCE(effective_date,date(at, '+7 hours')) AS effective_day
        FROM academic_membership_history WHERE student_id=? AND school_year=?
        ORDER BY effective_day,id''', (student_id, school_year)).fetchall()
    if not rows or any(r['effective_day'] is None for r in rows):
        return None
    active = None
    if legacy_initial and rows[0]['effective_date'] is None and rows[0]['action'] in ('enroll', 'baseline'):
        active = rows[0]['class_id']
    for row in rows:
        if row['effective_day'] > day:
            break
        action = row['action']
        if action in ('enroll', 'baseline', 'move'):
            active = row['class_id']
        elif action in ('leave', 'graduate', 'transfer_out', 'inactive', 'graduated', 'transferred'):
            active = None
        else:
            # Unknown legacy events must not grant access.
            active = None
    return active
