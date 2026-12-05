import importlib.util,sqlite3,tempfile,pathlib,subprocess,sys

def test_offline_export_and_hash_verification():
 root=pathlib.Path(__file__).resolve().parents[1]
 spec=importlib.util.spec_from_file_location('export_sqlite',root/'migration/export_sqlite.py')
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 with tempfile.TemporaryDirectory() as d:
  db=pathlib.Path(d)/'test.db';out=pathlib.Path(d)/'export'
  c=sqlite3.connect(db);c.execute('CREATE TABLE sample(id INTEGER PRIMARY KEY, label TEXT)');c.execute('INSERT INTO sample(label) VALUES(?)',('Unit Sekolah',));c.commit();c.close()
  manifest=module.export(db,out)
  assert manifest['tables']['sample']['rows']==1
  r=subprocess.run([sys.executable,str(root/'migration/verify_export.py'),str(out)],capture_output=True,text=True)
  assert r.returncode==0,r.stderr
  (out/'sample.jsonl').write_text('tampered')
  r=subprocess.run([sys.executable,str(root/'migration/verify_export.py'),str(out)],capture_output=True,text=True)
  assert r.returncode!=0
