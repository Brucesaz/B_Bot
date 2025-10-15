def _run(cmd,cwd=None):
    import subprocess
    p=subprocess.run(cmd,cwd=cwd,capture_output=True,text=True)
    return p.returncode,p.stdout,p.stderr
