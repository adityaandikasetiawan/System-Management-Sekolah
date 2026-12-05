"""Run manually with Chromium and Playwright installed; uses disposable database."""
import os, sys, tempfile, subprocess, socket, time, urllib.request, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 env=dict(os.environ,SMS_DB=str(Path(d)/'test.sqlite'),SMS_COOKIE_SECURE='0')
 seed="""from main import conn,hash_pw
with conn() as c:
 for i in (1,2):c.execute('INSERT INTO units(id,name,slug) VALUES(?,?,?)',(i,'Unit '+str(i),'u'+str(i)))
 for i,role in [(1,'admin'),(2,'teacher')]:c.execute('INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(?,?,?,?,?)',(i,'user'+str(i),hash_pw('password-123456'),role,1))
 c.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(1,1,'A','2026/2027')")
 c.execute("INSERT INTO academic_subjects(id,unit_id,code,name) VALUES(1,1,'MAT','Matematika')")
 c.execute("INSERT INTO academic_curricula(unit_id,code,name,school_year,active) VALUES(1,'K26','Kurikulum','2026/2027',1)")
 c.execute("INSERT INTO academic_allocations(curriculum_id,subject_id,class_id,semester,category,periods_per_week) VALUES(1,1,1,1,'required',4)")
"""
 subprocess.run([sys.executable,'-c',seed],cwd=ROOT/'backend',env=env,check=True)
 with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
 url=f'http://127.0.0.1:{port}'
 server=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--host','127.0.0.1','--port',str(port)],cwd=ROOT/'backend',env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 try:
  for _ in range(100):
   try:urllib.request.urlopen(url+'/health',timeout=1);break
   except Exception:time.sleep(.1)
  else:raise RuntimeError('Server unavailable')
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH') or shutil.which('chromium') or None,headless=True,args=['--no-sandbox'])
   page=browser.new_page(viewport={'width':1280,'height':800});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(url+'/site/workspace-v09.html');page.locator('#username').fill('user1');page.locator('#password').fill('password-123456');page.get_by_role('button',name='Masuk ke Workspace').click();page.get_by_role('button',name='Penugasan & Jadwal').click();page.get_by_role('heading',name='Tambah Penugasan').wait_for()
   f=page.locator('form').filter(has=page.locator('[name=allocation_id]'));f.locator('[name=allocation_id]').fill('1');f.locator('[name=teacher_id]').fill('2');f.get_by_role('button',name='Simpan').click();page.get_by_text('Matematika',exact=True).first.wait_for()
   f=page.locator('form').filter(has=page.locator('[name=end_minute]'))
   for k,v in {'assignment_id':'1','day':'1','start_minute':'480','end_minute':'560','room':'R1','periods':'2'}.items():f.locator(f'[name={k}]').fill(v)
   f.get_by_role('button',name='Simpan').click();page.get_by_text('r1',exact=True).wait_for()
   for width in [768,390]:
    page.set_viewport_size({'width':width,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+1'),f'Horizontal page overflow: {width}'
   assert not errors,errors
   browser.close();print('PASS: Chromium desktop workflow, tablet/mobile viewport overflow, no JS page errors')
 finally:server.terminate();server.wait(timeout=10)
