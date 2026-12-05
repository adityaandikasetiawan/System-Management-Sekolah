"""Optional guardian email, stored separately to avoid incidental disclosure in rosters."""
import re
from fastapi import HTTPException

def save_parent_email(c, student_id, email):
    if email is None or email == '':
        c.execute('DELETE FROM student_parent_contacts WHERE student_id=?',(student_id,))
        return
    email=email.strip()
    if len(email)>254 or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~.-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+",email) or '..' in email or email.startswith('.') or '.@' in email:
        raise HTTPException(422,'Invalid parent email')
    c.execute('INSERT INTO student_parent_contacts(student_id,email) VALUES(?,?) ON CONFLICT(student_id) DO UPDATE SET email=excluded.email',(student_id,email))

def student_contact_view(c,row,user):
    result=dict(row)
    if user['role'] in ('admin','admin_unit','tu','parent'):
        contact=c.execute('SELECT email FROM student_parent_contacts WHERE student_id=?',(row['id'],)).fetchone()
        result['parent_email']=contact['email'] if contact else None
    else:
        result.pop('parent_phone',None)
    return result
