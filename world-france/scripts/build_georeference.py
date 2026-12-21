#!/usr/bin/env python3
"""Build a geocentric local-frame manifest using IGN69 and the official RAF20 grid."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from pyproj import network
from pyproj.transformer import TransformerGroup

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("terrain_report",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    report=json.loads(a.terrain_report.read_text())
    ox,oy,z0=report["origin_lambert93"]
    network.set_network_enabled(True)
    group=TransformerGroup("EPSG:2154+5720","EPSG:4978",always_xy=True)
    if not group.transformers or not group.best_available:
      missing=[]
      for op in group.unavailable_operations:
        for grid in op.grids:
          missing.append({"name":grid.short_name,"url":grid.url})
      raise RuntimeError("Exact IGN69-to-ECEF operation unavailable; RAF20 grid missing or unsupported: "+json.dumps(missing))
    transformer=group.transformers[0]
    def xyz(x,y,z):
      out=transformer.transform(x,y,z,errcheck=True)
      return [float(v) for v in out]
    origin=xyz(ox,oy,z0)
    east=xyz(ox+1,oy,z0)
    north=xyz(ox,oy+1,z0)
    up=xyz(ox,oy,z0+1)
    basis=[[east[i]-origin[i] for i in range(3)],[north[i]-origin[i] for i in range(3)],[up[i]-origin[i] for i in range(3)]]
    result={
      "success":True,"horizontal_crs":"EPSG:2154","vertical_crs":"EPSG:5720 NGF-IGN69","target_crs":"EPSG:4978 geocentric",
      "vertical_operation":"Official IGN RAF20 grid via PROJ","lambert93_origin_m":[ox,oy],"ign69_origin_m":z0,
      "ecef_origin_m":origin,"basis_ecef_per_local_m":basis,
      "asset_local_coordinates":"Terrain XYZ relative to [originX,originY,originIGN69]; buildings and vegetation X/Y relative to originX/originY and Z absolute IGN69, so apply local Z translation -originIGN69.",
      "operation_description":transformer.description,
      "accuracy_m":transformer.accuracy
    }
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
