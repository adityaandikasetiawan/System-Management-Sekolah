"""Manual browser smoke test with a disposable database and no real provider."""
import os,sys,tempfile,subprocess,socket,time,urllib.request,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    env=dict(os.environ,SMS_DB=str(Path(d)/'test.sqlite'),SMS_COOKIE_SECURE='0',SMS_FINANCE_SANDBOX_ENABLED='0')
    seed='''from main import conn,hash_pw
from academic_teaching import school_today
s=school_today().isoformat();y=s[:4]
with conn() as c:
 c.execute("INSERT INTO units(id,name,slug,published) VALUES(1,'Unit Uji','test-unit',1)")
 c.execute("INSERT INTO users(id,username,password_hash,role,unit_id) VALUES(1,'tester',?,'admin',1)",(hash_pw('password-123456'),))
 c.execute("INSERT INTO academic_years(id,unit_id,name,starts,ends,active) VALUES(1,1,?,?,?,1)",(y,y+'-01-01',y+'-12-31'))
 c.execute("INSERT INTO academic_classes(id,unit_id,name,school_year) VALUES(1,1,'A',?)",(y,))
 c.execute("INSERT INTO students(id,nis,name,class_name,parent_phone,unit_id) VALUES(1,'N1','Siswa Uji','A','081234567890',1)")
 c.execute("INSERT INTO invoices(id,student_id,period,amount,due_date,unit_id) VALUES(1,1,?,100000,?,1)",(s[:7],s))
 c.execute("INSERT INTO ppdb_periods(id,unit_id,year_id,name,starts,ends) VALUES(1,1,1,'Gelombang Uji',?,?)",(s,s))
'''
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
            page=browser.new_page(viewport={'width':1280,'height':800});page.set_default_timeout(5000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url+'/site/workspace-v09.html',timeout=10000)
            page.locator('#username').fill('tester');page.locator('#password').fill('password-123456');page.get_by_role('button',name='Masuk ke Workspace').click();page.get_by_role('button',name='Operasional Keuangan').click();page.get_by_role('heading',name='Buku tagihan').wait_for();page.get_by_role('heading',name='Laporan penerimaan').wait_for()
            for width in (768,390):
                page.set_viewport_size({'width':width,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),f'Horizontal overflow {width}'
            page.get_by_role('button',name='PPDB',exact=True).click();page.get_by_role('heading',name='Periode PPDB').wait_for()
            public=browser.new_page();public.set_default_timeout(5000);public.goto(url+'/site/portal.html#/ppdb',timeout=10000);public.locator('#managedApply select').select_option('1');public.locator('#managedApply [name=name]').fill('Calon Uji');public.locator('#managedApply [name=parent_phone]').fill('081234567890');public.locator('#managedApply [name=consent]').check();public.locator('#managedApply button').click();public.locator('#applyResult').get_by_text('Pendaftaran diterima',exact=False).wait_for()
            assert not errors,errors
            browser.close();print('PASS: Finance and PPDB browser smoke test')
    finally:server.terminate();server.wait(timeout=10)
