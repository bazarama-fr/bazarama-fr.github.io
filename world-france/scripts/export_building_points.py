#!/usr/bin/env python3
"""Export only class-6 points from a clipped COPC to a compact XYZ CSV."""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("tile",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    pdal=shutil.which("pdal")
    if not pdal:
        print("PDAL CLI not found",file=sys.stderr); return 3
    a.out.parent.mkdir(parents=True,exist_ok=True)
    pipeline={"pipeline":[
      {"type":"readers.copc","filename":str(a.tile.resolve())},
      {"type":"filters.range","limits":"Classification[6:6]"},
      {"type":"writers.text","filename":str(a.out.resolve()),
       "format":"csv","order":"X,Y,Z,Classification","keep_unspecified":False}
    ]}
    tmp=a.out.with_suffix(".pipeline.json")
    tmp.write_text(json.dumps(pipeline,indent=2))
    try:
      r=subprocess.run([pdal,"pipeline",str(tmp)],capture_output=True,text=True,timeout=1800)
    finally: tmp.unlink(missing_ok=True)
    print(json.dumps({"returncode":r.returncode,"output_exists":a.out.is_file(),
      "output_bytes":a.out.stat().st_size if a.out.is_file() else 0,
      "stdout":r.stdout[-3000:],"stderr":r.stderr[-3000:]},indent=2))
    return 0 if r.returncode==0 and a.out.is_file() else 1
if __name__=="__main__": raise SystemExit(main())
