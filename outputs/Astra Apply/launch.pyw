"""Start the dashboard on this PC, or open the already running copy."""
import os,sys,webbrowser,json,traceback,threading,time
from urllib.request import urlopen,build_opener,ProxyHandler
from pathlib import Path
import ctypes
sys.dont_write_bytecode=True
def main():
    from server import Server,PORT
    import workspace as ws
    url=f'http://127.0.0.1:{PORT}/'
    client=build_opener(ProxyHandler({}))
    def up():
        try:
            with client.open(url+'health',timeout=.45) as resp:return json.load(resp).get('app')=='Astra Apply'
        except Exception:return False
    if '--check' in sys.argv:
        from tailoring import MASTER_PATH
        from applications import worker
        ws.init()
        diagnostics=ws.diagnostics()
        if not diagnostics['ok']:raise RuntimeError('Workspace check failed. '+str(diagnostics))
        print('Runtime and workspace OK · '+url)
        return
    if up():
        if '--no-open' not in sys.argv:webbrowser.open(url)
        return
    with Server(PORT) as http:
        ws.init();ws.recover()
        def ready():
            for _ in range(45):
                if up():
                    webbrowser.open(url);return
                time.sleep(.2)
        if '--no-open' not in sys.argv:threading.Thread(target=ready,daemon=True).start()
        try:http.serve_forever()
        finally:http.jobs.executor.shutdown(wait=True,cancel_futures=True)
if __name__=='__main__':
    try:main()
    except Exception as exc:
        if '--check' in sys.argv:raise
        folder=Path(os.getenv('LOCALAPPDATA'))/'AstraApply'
        folder.mkdir(exist_ok=True,parents=True)
        with (folder/'startup.log').open('a',encoding='utf8') as log:traceback.print_exc(file=log)
        ctypes.windll.user32.MessageBoxW(0,'Could not open Astra Apply. '+str(exc)[:240]+'\nSee '+str(folder/'startup.log'),'Astra Apply',16)
