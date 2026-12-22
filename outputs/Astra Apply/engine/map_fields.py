"""Local, single-pass field resolver for the browser. No access to the network."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from answers import answer
payload=json.load(sys.stdin)
print(json.dumps([answer(q,payload['profile'],payload['job'],payload['brief'],payload['local']) for q in payload['fields']]))
