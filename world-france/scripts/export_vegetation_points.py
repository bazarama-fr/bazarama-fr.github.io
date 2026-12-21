#!/usr/bin/env python3
"""Export classified vegetation points (classes 3, 4, 5) from a COPC file to CSV."""
from __future__ import annotations
import argparse, json, subprocess
from pathlib import Path

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("inputs",nargs="+",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    pipeline=[
      *[{"type":"readers.copc","filename":str(x)} for x in a.inputs],\n      {"type":"filters.merge"},
      {"type":"filters.range","limits":"Classification[3:5]"},
      {"type":"writers.text","filename":str(a.out),"format":"csv","order":"X,Y,Z,Classification"}
    ]
    a.out.parent.mkdir(parents=True,exist_ok=True)
    result=subprocess.run(["pdal","pipeline","--stdin"],input=json.dumps(pipeline),text=True,capture_output=True)
    if result.returncode:
      raise SystemExit(result.stderr or result.stdout)
    if not a.out.exists():
      raise SystemExit("PDAL produced no vegetation points (empty optional layer).")
    print(json.dumps({"inputs":[str(x) for x in a.inputs],"output":str(a.out),"bytes":a.out.stat().st_size,"classes":[3,4,5]}))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
