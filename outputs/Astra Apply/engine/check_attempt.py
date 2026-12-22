"""Read only. An expired, changed or already resolved reservation cannot proceed."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from applications import verify_attempt

if __name__=='__main__':
    sys.exit(0 if verify_attempt(json.load(sys.stdin)) else 1)
