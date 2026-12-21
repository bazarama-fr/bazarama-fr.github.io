#!/usr/bin/env python3
"""Build approximate clustered canopy proxies from IGN LiDAR vegetation points."""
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
    p.add_argument("--origin-x",type=float,default=1000300.0)
    p.add_argument("--origin-y",type=float,default=6718500.0)
    a=p.parse_args()
    points=[]
    for input_path in a.inputs:
      with input_path.open(newline="") as f:
        for row in csv.DictReader(f):
          try: points.append((float(row["X"]),float(row["Y"]),float(row["Z"])))
          except (KeyError,ValueError): continue
    if len(points)<a.min_points:
      raise SystemExit(f"Not enough vegetation points: {len(points)}")
    xyz=np.asarray(points,dtype=np.float64)
    xyz[:,0]-=a.origin_x
    xyz[:,1]-=a.origin_y
    voxel=np.floor(xyz/0.75).astype(np.int64)
    _,keep=np.unique(voxel,axis=0,return_index=True)
    xyz=xyz[np.sort(keep)]
    if len(xyz)>a.max_points:
      xyz=xyz[np.linspace(0,len(xyz)-1,a.max_points,dtype=int)]
    labels=DBSCAN(eps=a.eps,min_samples=a.min_points,n_jobs=-1).fit_predict(xyz)
    scene=trimesh.Scene()
    made=0
    for label in np.unique(labels):
      if label < 0: continue
      cluster=xyz[labels==label]
      if len(cluster)<a.min_points: continue
      # Keep each canopy upright: fit horizontal spread in XY, but use
      # measured vertical percentiles for crown height instead of tilted 3D PCA.
      center=np.array([cluster[:,0].mean(),cluster[:,1].mean(),np.median(cluster[:,2])])
      vals2,vecs2=np.linalg.eigh(np.cov(cluster[:,:2],rowvar=False))
      rx,ry=np.clip(np.sqrt(np.maximum(vals2[::-1],0.12))*2.1,[0.65,0.65],[5.0,5.0])
      z05,z95=np.percentile(cluster[:,2],[5,95])
      rz=float(np.clip((z95-z05)*0.65,0.55,7.0))
      crown=trimesh.creation.icosphere(subdivisions=2,radius=1.0)
      matrix=np.eye(4)
      matrix[:2,0]=vecs2[:,1]*rx
      matrix[:2,1]=vecs2[:,0]*ry
      matrix[2,2]=rz
      matrix[:3,3]=center
      crown.apply_transform(matrix)
      crown.visual.vertex_colors=[62,132,78,255]
      scene.add_geometry(crown,node_name=f"canopy-{made}")
      made+=1
    if made==0: raise SystemExit("No vegetation clusters met the minimum point count.")
    a.out.parent.mkdir(parents=True,exist_ok=True)
    scene.export(a.out)
    report={"success":True,"input_points":len(points),"points_after_voxel_reduction":len(xyz),"canopy_clusters":made,"eps_m":a.eps,"minimum_points":a.min_points,"output":str(a.out),"local_origin_lambert93":[a.origin_x,a.origin_y],"z_reference":"IGN69 absolute; viewer must apply RAF20 vertical conversion","limitations":["Ellipsoidal canopy proxies, not individual botanical tree models.","No trunks, species identification, or photorealistic foliage textures.","Clusters can combine adjacent trees where crowns touch."]}
    a.out.with_suffix(".report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    return 0
if __name__=="__main__": raise SystemExit(main())
