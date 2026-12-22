"""Local entry point shared by Codex chats."""
import os,sys,subprocess
from pathlib import Path
def main():
    root=Path(__file__).resolve().parent
    directory=Path((root/'application.txt').read_text(encoding='utf-8-sig').strip())
    if not (directory/'cli.py').is_file():raise SystemExit('Astra Apply has moved. Update scripts/application.txt in the job-agent skill.')
    if sys.argv[1:]==['open']:
        pythonw=Path(sys.executable).with_name('pythonw.exe')
        subprocess.Popen([str(pythonw),'-B',str(directory/'launch.pyw')],cwd=directory,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        return
    sys.path.insert(0,str(directory))
    from cli import cli,dump
    sys.stdout.reconfigure(encoding='utf8')
    try:print(dump(cli()))
    except Exception as exc:print(dump({'error':str(exc)[:600]}));sys.exit(1)
if __name__=='__main__':main()
