"""Self-service overview: current linked employee, no private document contents."""
from datetime import datetime,timedelta,date
from zoneinfo import ZoneInfo
from typing import Optional
from fastapi import Header,Response,HTTPException

def register(app,conn,require):
    @app.get('/api/v1/employee-portal/overview')
    def overview(response:Response,authorization:Optional[str]=Header(None)):
        u=require(authorization,['admin_unit','teacher','staff','tu','principal','librarian','counselor'])
        response.headers['Cache-Control']='no-store'
        uid=u['unit_id']; actor=u['id']; today=datetime.now(ZoneInfo('Asia/Jakarta')).date(); day=str(today); start=str(today-timedelta(days=29)); end=str(today+timedelta(days=30))
        with conn() as c:
            c.execute('BEGIN')
            e=c.execute('''SELECT e.id,e.employee_no,e.name,e.employment,e.joined_on,e.unit_id,p.name AS position,d.name AS department,n.name AS unit_name FROM hr_directory_employees e JOIN hr_directory_masters p ON p.id=e.position_id AND p.unit_id=e.unit_id JOIN hr_directory_masters d ON d.id=e.department_id AND d.unit_id=e.unit_id JOIN units n ON n.id=e.unit_id WHERE e.user_id=? AND e.unit_id=? AND e.active=1''',(actor,uid)).fetchone()
            if not e:raise HTTPException(403,'Active linked employee required')
            eid=e['id']; truncated=[]
            def rows(label,sql,args):
                data=[dict(r) for r in c.execute(sql+' LIMIT 101',args)]
                if len(data)>100:truncated.append(label)
                return data[:100]
            attendance=rows('attendance','SELECT day,check_in,check_out,late_minutes FROM hr_time_records WHERE employee_id=? AND unit_id=? AND day BETWEEN ? AND ? ORDER BY day DESC',(eid,uid,start,day))
            count,late=c.execute('SELECT COUNT(*),COALESCE(SUM(late_minutes),0) FROM hr_time_records WHERE employee_id=? AND unit_id=? AND day BETWEEN ? AND ?',(eid,uid,start,day)).fetchone()
            q=c.execute('SELECT days FROM hr_leave_quotas WHERE employee_id=? AND year=?',(eid,today.year)).fetchone(); quota=q[0] if q else 0
            used=c.execute("SELECT COALESCE(SUM(days),0) FROM hr_leave_requests WHERE employee_id=? AND kind='annual' AND status='approved' AND substr(starts,1,4)=?",(eid,str(today.year))).fetchone()[0]
            leaves=rows('leaves','SELECT id,kind,starts,ends,days,status FROM hr_leave_requests WHERE employee_id=? AND unit_id=? ORDER BY starts DESC,id DESC',(eid,uid))
            contracts=rows('contracts','SELECT id,reference,starts,ends FROM hr_contracts WHERE employee_id=? AND unit_id=? ORDER BY starts DESC,id DESC',(eid,uid))
            for contract in contracts:contract['days_until_end']=(date.fromisoformat(contract['ends'])-today).days
            operations=rows('operations','SELECT id,title,status,due_on FROM hr_ops_requests WHERE unit_id=? AND (requester_id=? OR employee_id=?) ORDER BY id DESC',(uid,actor,eid))
            assets=rows('assets','SELECT o.id,a.name,o.kind,o.status,o.due_on FROM asset_operations o JOIN asset_register a ON a.id=o.asset_id AND a.unit_id=o.unit_id WHERE o.unit_id=? AND (o.requester_id=? OR o.employee_id=?) ORDER BY o.id DESC',(uid,actor,eid))
            calendar=rows('calendar',"""SELECT e.id,e.kind,e.title,e.body,e.starts,e.ends,r.read_at FROM calendar_entries e LEFT JOIN calendar_entry_reads r ON r.entry_id=e.id AND r.user_id=? WHERE (e.unit_id IS NULL OR e.unit_id=?) AND e.status='published' AND e.target IN ('all',?) AND e.starts<=? AND e.ends>=? AND (e.kind<>'announcement' OR (e.starts<=? AND e.ends>=?)) ORDER BY e.starts,e.id""",(actor,uid,u['role'],end,day,day,day))
            return dict(profile=dict(e),as_of=day,summary={'attendance_days_30d':count,'late_minutes_30d':late,'quota_year':today.year,'quota_configured':q is not None,'quota_days':quota,'used_days':used,'remaining_days':quota-used},attendance=attendance,leaves=leaves,contracts=contracts,operations=operations,assets=assets,calendar=calendar,truncated=truncated)
