"""Generate a candidate manifest, not a formal frozen input."""
import argparse
from pathlib import Path
from model import canonical, manifest, sha

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("pilot","matrix"))
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    data=canonical(manifest(args.mode))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("xb") as f:
        f.write(data)
    print("CANDIDATE_NOT_FROZEN",args.mode,len(data),"bytes",sha(data),flush=True)

if __name__=="__main__":
    main()
