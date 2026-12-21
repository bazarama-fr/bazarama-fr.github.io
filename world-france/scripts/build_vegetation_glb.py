#!/usr/bin/env python3
"""Build a lightweight, explicitly approximate canopy mesh from classified LiDAR points."""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
import numpy as np
import trimesh
from sklearn.cluster import DBSCAN

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("inputs",nargs="+",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--eps",type=float,default=2.2)
    p.add_argument("--min-points",type=int,default=18)
    p.add_argument("--max-points",type=int,default=120000)
    a=p.parse_args()
    points=[]
    with a.input.open(newline="") as f:
      reader=csv.DictReader(f)
      for row in reader:
        try: points.append((float(row["X"]),float(row["Y"]),float(row["Z"])))
        except (KeyError,ValueError): continue
    if len(points)<a.min_points:
      raise SystemExit(f"Not enough vegetation points: {len(points)}")
    xyz=np.asarray(points,dtype=np.float64)
    # Deterministic voxel reduction bounds memory on dense canopy returns.
    # Convert Lambert-93 source coordinates into a shared local origin.\n    origin_x,origin_y=1000300.0,6718500.0\n    xyz[:,0]-=origin_x\n    xyz[:,1]-=origin_y\n    voxel=np.floor(xyz/0.75).astype(np.int64)
    _,keep=np.unique(voxel,axis=0,return_index=True)
    xyz=xyz[np.sort(keep)]
    if len(xyz)>a.max_points:
      idx=np.linspace(0,len(xyz)-1,a.max_points,dtype=int)
      xyz=xyz[idx]
    labels=DBSCAN(eps=a.eps,min_samples=a.min_points,n_jobs=-1).fit_predict(xyz)
    scene=trimesh.Scene()
    made=0
    for label in np.unique(labels):
      if label < 0: continue
      cluster=xyz[labels==label]
      if len(cluster)<a.min_points: continue
      center=cluster.mean(axis=0)
      cov=np.cov(cluster-center,rowvar=False)
      vals,vecs=np.linalg.eigh(cov)
      vals=np.maximum(vals,0.12)
      # Ellipsoidal crowns are a lightweight visual proxy, not botanical reconstruction.
      radii=np.sqrt(vals)*2.1
      radii=np.clip(radii,[0.65,0.65,0.55],[5.0,5.0,7.0])
      sphere=trimesh.creation.icosphere(subdivisions=2,radius=1.0)
      transform=np.eye(4)
      transform[:3,:3]=vecs @ np.diag(radii)
      transform[:3,3]=center
      sphere.apply_transform(transform)
      sphere.visual.vertex_colors=[62,132,78,255]
      scene.add_geometry(sphere,node_name=f"canopy-{made}")
      made+=1
    if made==0: raise SystemExit("No vegetation clusters met the minimum point count.")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    scene.export(a.out)
    report={"success":True,"input_points":len(points),"points_after_voxel_reduction":len(xyz),"canopy_clusters":made,"eps_m":a.eps,"minimum_points":a.min_points,"output":str(a.out),"local_origin_lambert93":[origin_x,origin_y],"coordinates":"local XY in metres; Z remains IGN69 absolute","limitations":["Ellipsoidal canopy proxies from LiDAR vegetation points; not individual botanical tree models.","No trunks, species identification, or photorealistic foliage textures.","Clusters can combine adjacent trees where crowns touch."]}
    a.out.with_suffix(".report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
