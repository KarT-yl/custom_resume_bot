"""Update the user's dedicated skill without copying private records."""
from pathlib import Path
import os,shutil
source=Path(__file__).resolve().parent
target=Path(os.getenv("CODEX_HOME") or Path.home()/".codex")/"skills"/"job-agent"
for sub in ['scripts','agents']:(target/sub).mkdir(exist_ok=True,parents=True)
shutil.copy2(source/'SKILL.md',target/'SKILL.md')
shutil.copy2(source/'astra.py',target/'scripts'/'astra.py')
shutil.copy2(source/'openai.yaml',target/'agents'/'openai.yaml')
(target/'scripts'/'application.txt').write_text(str(source.parent),encoding='utf8')
print('Installed at',target)
