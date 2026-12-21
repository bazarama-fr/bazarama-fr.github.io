#!/usr/bin/env python3
"""Associate measured class-6 LiDAR points with BD TOPO footprints and fit roof planes.

The output is a diagnostic dataset, not a finished multi-facet roof mesh. A
single plane is reported only where enough measured roof points exist.
"""
from __future__ import annotations
import argparse,csv,json
from collections import defaultdict
from pathlib import Path
import numpy as np
from pyproj import Transformer
from shapely.geometry import Point,shape
from shapely.ops import transform
from shapely.strtree import STRtree

def parts(g):
    s=shape(g)
    if s.geom_type=="Polygon": return [s]
    if s.geom_type=="MultiPolygon": return list(s.geoms)
    return []

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("geojson",type=Path); p.add_argument("points_csv",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--min-points",type=int,default=30)
    a=p.parse_args()
    tr=Transformer.from_crs("EPSG:4326","EPSG:2154",always_xy=True)
    geoms=[]; owners=[]
    data=json.loads(a.geojson.read_text())
    for fi,f in enumerate(data.get("features",[])):
      for poly in parts(f.get("geometry") or {}):
        geoms.append(transform(tr.transform,poly)); owners.append(fi)
    tree=STRtree(geoms)
    samples=defaultdict(list); total=0; matched=0
    with a.points_csv.open(newline="",encoding="utf-8-sig") as src:
      reader=csv.DictReader(src)
      for row in reader:
        try: x,y,z=float(row["X"]),float(row["Y"]),float(row["Z"])
        except (KeyError,ValueError): continue
        total+=1; pt=Point(x,y)
        candidates=tree.query(pt)
        for idx in candidates:
          idx=int(idx)
          if geoms[idx].covers(pt):
            samples[owners[idx]].append((x,y,z)); matched+=1; break
    output=[]
    for fi,pts in samples.items():
      arr=np.asarray(pts,dtype=float)
      if len(arr)<a.min_points: continue
      # Center XY before least-squares fitting for numerical stability.
      cx,cy=arr[:,:2].mean(axis=0)
      A=np.column_stack((arr[:,0]-cx,arr[:,1]-cy,np.ones(len(arr))))
      coeff,_,_,_=np.linalg.lstsq(A,arr[:,2],rcond=None)
      residual=arr[:,2]-A@coeff
      slope=float(np.degrees(np.arctan(np.hypot(coeff[0],coeff[1]))))
      output.append({"feature_index":fi,"roof_points":len(arr),
        "plane_a":float(coeff[0]),"plane_b":float(coeff[1]),
        "plane_z_at_centroid":float(coeff[2]),"centroid_lambert93":[float(cx),float(cy)],
        "slope_degrees":slope,"rmse_m":float(np.sqrt(np.mean(residual**2))),
        "z_min_m":float(arr[:,2].min()),"z_max_m":float(arr[:,2].max())})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps({"source":"IGN LiDAR HD class 6 + BD TOPO",
      "input_class6_points":total,"points_assigned_to_footprints":matched,
      "buildings_with_plane_estimate":len(output),"minimum_points_per_building":a.min_points,
      "roof_plane_estimates":output,
      "limitations":["One least-squares plane per building is diagnostic only.",
       "Complex roofs require multi-plane segmentation (RANSAC/region growing).",
       "This report does not yet generate pitched-roof geometry."]},
      ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"input_points":total,"assigned_points":matched,
      "buildings_with_plane_estimate":len(output),"report":str(a.out)},indent=2))
if __name__=="__main__": main()
