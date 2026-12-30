import pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run(file):
    p=subprocess.run([sys.executable,str(ROOT/"src"/"nexara.py"),str(ROOT/"examples"/file)],capture_output=True,text=True)
    assert p.returncode==0, p.stderr
    return p.stdout.strip()
assert run("hello.nx")=="NEXARA hidup!"
assert run("variable.nx")=="42"
print("NEXARA prototype tests: 2 passed")
