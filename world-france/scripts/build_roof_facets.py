#!/usr/bin/env python3
"""Segment measured class-6 LiDAR returns into roof planes and export clipped facet meshes."""
from __future__ import annotations
import argparse, csv, json
from collections import defaultdict
from pathlib import Path
import numpy as np
import trimesh
from pyproj import Transformer
from shapely.geometry import Point, Polygon, MultiPolygon, shape
from shapely.ops import transform as transform_geometry, triangulate
from shapely.strtree import STRtree

ORIGIN_X,ORIGIN_Y=1000300.0,6718500.0

def parts(g):
    geom=shape(g)
    if geom.geom_type=="Polygon": return [geom]
    if geom.geom_type=="MultiPolygon": return list(geom.geoms)
    return []

def plane_ransac(values,threshold,rng,trials=90):
    xy=values[:,:2]; z=values[:,2]
    center=xy.mean(axis=0)
    local=xy-center
    best=None
    for _ in range(trials):
      ids=rng.choice(len(values),3,replace=False)
      design=np.column_stack((local[ids],np.ones(3)))
      if abs(np.linalg.det(design))<1e-8: continue
      coef_local=np.linalg.solve(design,z[ids])
      residual=np.abs(z-(local[:,0]*coef_local[0]+local[:,1]*coef_local[1]+coef_local[2]))
      mask=residual<=threshold
      count=int(mask.sum())
      if best is None or count>best[0]: best=(count,mask)
    if best is None or best[0]<20: return None
    mask=best[1]
    design=np.column_stack((local[mask],np.ones(mask.sum())))
    coef_local=np.linalg.lstsq(design,z[mask],rcond=None)[0]
    residual=np.abs(z-(local[:,0]*coef_local[0]+local[:,1]*coef_local[1]+coef_local[2]))
    mask=residual<=threshold
    if mask.sum()<20: return None
    design=np.column_stack((local[mask],np.ones(mask.sum())))
    coef_local=np.linalg.lstsq(design,z[mask],rcond=None)[0]
    coef=np.array([coef_local[0],coef_local[1],coef_local[2]-coef_local[0]*center[0]-coef_local[1]*center[1]])
    return coef,mask

def polygon_members(g):
    if g.geom_type=="Polygon": return [g]
    if g.geom_type=="MultiPolygon": return list(g.geoms)
    if g.geom_type=="GeometryCollection":
      return [p for x in g.geoms for p in polygon_members(x)]
    return []

def main():
    p=argparse.ArgumentParser()
    p.add_argument("geojson",type=Path); p.add_argument("points_csv",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--threshold",type=float,default=0.28)
    p.add_argument("--min-points",type=int,default=45)
    p.add_argument("--max-planes",type=int,default=6)
    a=p.parse_args()
    transformer=Transformer.from_crs("EPSG:4326","EPSG:2154",always_xy=True)
    data=json.loads(a.geojson.read_text())
    geoms=[]; owners=[]
    for fi,feature in enumerate(data.get("features",[])):
      for poly in parts(feature.get("geometry") or {}):
        projected=transform_geometry(transformer.transform,poly)
        if not projected.is_empty:
          geoms.append(projected); owners.append(fi)
    samples=defaultdict(list); total=0; assigned=0
    if geoms:
      tree=STRtree(geoms)
      with a.points_csv.open(newline="",encoding="utf-8-sig") as src:
        reader=csv.DictReader(src)
        if not reader.fieldnames or not {"X","Y","Z"}.issubset(reader.fieldnames):
          raise RuntimeError("PDAL CSV must contain X,Y,Z columns")
        for row in reader:
          try: x,y,z=float(row["X"]),float(row["Y"]),float(row["Z"])
          except (TypeError,ValueError): continue
          total+=1; pt=Point(x,y)
          for idx in tree.query(pt):
            idx=int(idx)
            if geoms[idx].covers(pt):
              samples[owners[idx]].append((x,y,z)); assigned+=1; break
    rng=np.random.default_rng(20261221)
    vertices=[]; faces=[]; facet_count=0; building_count=0; planes_report=[]
    for fi,pts in samples.items():
      remaining=np.asarray(pts,dtype=float)
      if len(remaining)<a.min_points: continue
      feature_polys=parts(data["features"][fi].get("geometry") or {})
      projected_parts=[transform_geometry(transformer.transform,g) for g in feature_polys]
      made_for_building=0
      for _ in range(a.max_planes):
        if len(remaining)<a.min_points: break
        fitted=plane_ransac(remaining,a.threshold,rng)
        if fitted is None: break
        coef,mask=fitted; inliers=remaining[mask]
        hull=Polygon(inliers[:,:2]).convex_hull
        clipped=None
        for footprint in projected_parts:
          intersection=hull.intersection(footprint)
          if not intersection.is_empty:
            clipped=intersection if clipped is None else clipped.union(intersection)
        if clipped is not None and clipped.area>=1.0:
          for poly in polygon_members(clipped):
            for tri in triangulate(poly):
              if not poly.covers(tri.representative_point()): continue
              coords=list(tri.exterior.coords)[:3]
              start=len(vertices)
              for coord in coords:
                x,y=coord[0],coord[1]
                z=coef[0]*x+coef[1]*y+coef[2]
                vertices.append([x-ORIGIN_X,y-ORIGIN_Y,z])
              faces.append([start,start+1,start+2])
              facet_count+=1
          made_for_building+=1
          planes_report.append({"feature_index":fi,"points":int(mask.sum()),"slope_degrees":float(np.degrees(np.arctan(np.hypot(coef[0],coef[1])))),"rmse_m":float(np.sqrt(np.mean((inliers[:,2]-(inliers[:,0]*coef[0]+inliers[:,1]*coef[1]+coef[2]))**2)))})
        remaining=remaining[~mask]
      if made_for_building: building_count+=1
    if not faces: raise RuntimeError("No stable roof planes found; no roof mesh exported.")
    mesh=trimesh.Trimesh(vertices=np.asarray(vertices),faces=np.asarray(faces),process=True)
    mesh.fix_normals()
    mesh.visual.face_colors=np.tile(np.array([151,72,54,255],dtype=np.uint8),(len(mesh.faces),1))
    scene=trimesh.Scene(); scene.add_geometry(mesh,node_name="delle-measured-roof-facets")
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_bytes(scene.export(file_type="glb"))
    report={"success":True,"input_class6_points":total,"points_assigned_to_footprints":assigned,"buildings_with_roof_facets":building_count,"roof_facets":len(planes_report),"triangles":len(mesh.faces),"local_origin_lambert93":[ORIGIN_X,ORIGIN_Y],"threshold_m":a.threshold,"max_planes_per_building":a.max_planes,"plane_diagnostics":planes_report,"limitations":["Roof facets are fitted to classified roof returns and clipped to BD TOPO footprints.","Small dormers, chimneys and hidden roof sections may be omitted.","No façade textures, windows or photorealistic materials are generated."]}
    a.out.with_suffix(".report.json").write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!="plane_diagnostics"},indent=2))
if __name__=="__main__": main()
