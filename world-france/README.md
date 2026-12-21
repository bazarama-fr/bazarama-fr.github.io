# BAZARAMA WORLD — France / prototype LiDAR HD

This workstream is isolated from production. It must not be merged into `main`, and it must not modify or merge PR #3.

## Scope

- Initial territory: Delle (Territoire de Belfort), then extend progressively across metropolitan France.
- Target: a mobile-first CesiumJS proof of concept backed by IGN open data.
- Keep the existing BAZARAMA application and its mystery/discovery data untouched until the prototype is independently validated.

## Data sources and roles

1. **IGN LiDAR HD classified point clouds** (`.copc.laz` / LAZ 1.4): source for classified ground, buildings (class 6), vegetation (classes 3–5), water and other objects. IGN describes a nominal density of at least 10 pulses/m² (5 above 3,200 m) and 1 km² tiles. Individual HD tiles can be very large (roughly 500 MB–2 GB), so never send raw tiles to a phone.
2. **IGN LiDAR HD terrain/surface/height rasters**: MNT for ground terrain, MNS for surface, MNH for height above ground. Available products are distributed as 1 km tiles; 50 cm grids are documented. Confirm actual availability for every tile before processing.
3. **IGN BD TOPO**: vector building footprints and height/altimetry attributes. Use as a building-geometry baseline and cross-check, not as a substitute for LiDAR roof geometry.
4. **IGN orthophotos**: optional texture/context source, subject to the applicable service and licence conditions.

Official references:
- https://lidarhd.ign.fr/
- https://geoservices.ign.fr/lidarhd
- https://geoservices.ign.fr/bdtopo
- https://cartes.gouv.fr/telechargement/IGNF_NUAGES-DE-POINTS-LIDAR-HD
- https://cartes.gouv.fr/telechargement/IGNF_MNT-LIDAR-HD
- https://cartes.gouv.fr/telechargement/IGNF_MNS-LIDAR-HD
- https://cartes.gouv.fr/telechargement/IGNF_MNH-LIDAR-HD
- https://imagerie.esrifrance.fr/CouvertureLidarHD/
- https://www.data.gouv.fr/dataservices/api-geoplateforme-diffusion-dobjets-wfs

## Required preflight for Delle

Do not assume coverage from the national programme description. Query the current IGN metadata/catalogue for the Delle area of interest and record, per 1 km tile:

- tile identifier and footprint;
- product type (classified point cloud, MNT, MNS, MNH);
- acquisition/processing date and version;
- download URL and availability status;
- CRS / vertical reference;
- licence and attribution requirements;
- missing-data / restricted-area flags.

A first automated WFS check is provided:

```bash
python3 world-france/scripts/check_ign_coverage.py
```

It queries the explicit IGN metadata layer `IGNF_LIDAR-HD_METADONNEE:metadata` with a spatial WFS GetFeature request in Lambert-93 (EPSG:2154), following the coordinate convention used in IGN/INRAE extraction examples. It independently queries the Theia consolidated STAC collection `lidarhd` as fallback/cross-check using WGS84. It follows WFS `STARTINDEX` pages and STAC `rel=next` links (with a safety cap), extracts published point-cloud and derived-raster links (`url_npl`, `url_mnt`, `url_mns`, `url_mnh`, or STAC assets), and normalizes IGN download URLs to the recommended `/chunk/telechargement/` route for subsequent remote point-cloud access. It uses only Python's standard library and does not download point-cloud data. Save the JSON output with the prototype's source manifest. A catalogue hit is not proof that the linked file is currently downloadable or valid: check HTTP status, file integrity, CRS, vertical datum, acquisition date, point classes and licence before processing. If both catalogues fail, inspect the official download interface manually; do not infer missing coverage from a service error.

**Current research update:** the IGN metadata WFS layer is explicitly documented by the INRAE LiDAR HD tutorial as the recommended source for tile footprints and links to point clouds and derived rasters. The same tutorial documents the MTD STAC catalogue as a consolidated, regularly updated source. The IGN metadata service is described by IGN staff as a newer, still evolving resource, so the script records failures and cross-checks STAC rather than silently treating an empty WFS response as no coverage. The metadata field names documented by INRAE include `url_npl`, `url_mnt`, `url_mns` and `url_mnh`.

If WFS is unavailable, use the official cartes.gouv.fr LiDAR download pages or the Esri France coverage application to select the Delle footprint. These are selection/download interfaces, not proof that a particular Delle tile is present until the selection returns a tile and a download URL.

The area of interest should start as a small Delle town-centre rectangle (roughly 2 km × 2 km), then expand only after the first tile pipeline succeeds. Do not fetch a whole 50 km acquisition block or all France for the prototype.

## Local tile validation

After downloading one tile manually from the official catalogue, validate it locally before any processing:

```bash
python3 world-france/scripts/validate_lidar_tile.py /path/to/tile.copc.laz --out tile-validation.json
```

This helper requires the PDAL command-line tool. It records file size, PDAL version, metadata, schema and statistics output. It does not modify the source file, reproject it, generate meshes or upload the point cloud. Preserve the resulting JSON beside the source manifest. A successful PDAL inspection is necessary but not sufficient: manually verify CRS, vertical reference, spatial bounds, classification values and catalogue provenance.

## Processing pipeline

1. Fetch only confirmed Delle tiles from the IGN catalogue.
2. Validate COPC/LAZ headers, CRS, point count, classes, bounds and metadata.
3. Build ground terrain from MNT (or classified ground points where necessary); preserve the vertical datum and convert explicitly to the Cesium terrain coordinate convention.
4. Segment class-6 building points; combine with BD TOPO footprints to repair incomplete outlines and associate roof points with each footprint.
5. Reconstruct roof planes/ridges and walls as geometry. LiDAR points alone are not a ready-made textured mesh; do not claim photorealistic façades where no façade/texture source exists.
6. Classify vegetation and create simplified tree/canopy instances for mobile rendering.
7. Generate tiled 3D assets (3D Tiles/glTF for buildings and vegetation; quantized-mesh or another Cesium-compatible terrain format for terrain). Keep source data and generated assets versioned separately.
8. Validate tile bounds, georeferencing, normals, LOD transitions, memory use and attribution before browser integration.

## Browser architecture

- CesiumJS is the isolated prototype renderer.
- Stream only processed, spatially bounded tiles; never download raw COPC/LAZ into the browser.
- Use distance-based LOD, request throttling, cache limits and conservative mobile quality settings.
- Keep mystery markers and discovery state in a separate application layer so renderer changes cannot corrupt game state.
- Any Cesium ion token or other credential must be supplied through deployment secrets/configuration, never committed to Git.

## Acceptance criteria

- The Delle prototype opens on Android and desktop without blocking the existing BAZARAMA app.
- Ground terrain, buildings and vegetation align geographically with the IGN source.
- At least one real Delle tile is processed and rendered; a demo made only from synthetic houses does not count.
- Zooming in/out does not make buildings disappear permanently; tile transitions are stable.
- The prototype reports tile ID, source date, loaded feature counts and rendering errors in a diagnostic panel.
- Mobile memory and frame-time budgets are measured on a real Android device.
- No production deployment until the user has reviewed the prototype on mobile.

## Important limitations

- LiDAR HD is a classified point cloud, not a ready-to-display 3D city model.
- The building class captures roofs and façades where acquired, but it does not automatically provide complete photographic façade textures or architectural semantics.
- National coverage is being produced progressively. Delle coverage must be verified against the current tile catalogue before claiming it is available.
- Restricted aerial-capture areas and no-data cells must remain no-data; do not fabricate source coverage.


## Targeted technical references added

- INRAE LiDAR HD tutorial (IGN metadata WFS, STAC fallback, field names, 1 km tile naming): https://lidar.pages-forge.inrae.fr/lidarHD/articles/lidarHD.html
- Example of spatial WFS queries and remote COPC extraction with PDAL Wrench: https://gist.github.com/esgn/4bbf298ad76f4d72e9f3c133cbc96cf1
- MTD consolidated STAC catalogue: https://browser.stac.teledetection.fr/collections/lidarhd
- STAC API root: https://api.stac.teledetection.fr
- IGN download service source/OpenAPI: https://github.com/IGNF/cartes.gouv.fr-telechargement


## Remote extraction without downloading whole source tiles

The LiDAR HD COPC tiles are spatially indexed. For later processing, PDAL can read only points inside a local bounding box from a remote COPC URL, using `readers.copc` with `bounds`. PDAL Wrench also documents clipping against remote Virtual Point Clouds (VPC) using the IGN `/chunk/telechargement/` route. This can reduce transfer and storage for a small Delle test area, but it is a processing-stage operation, not a browser feature.

Reference workflow (adapt the bounds to the selected Delle tile and keep EPSG:2154):
```json
[
  {
    "type": "readers.copc",
    "filename": "https://data.geopf.fr/chunk/telechargement/<verified-copc-url>",
    "bounds": "([1000932,1002879],[6717135,6720349])"
  },
  {
    "type": "writers.copc",
    "filename": "delle-extract.copc.laz"
  }
]
```

Do not run this template until a real `url_npl` has been returned by the catalogue and its CRS and availability have been checked. The placeholder URL is deliberately not a real download link.

Technical references:
- INRAE LiDAR HD tutorial: https://lidar.pages-forge.inrae.fr/lidarHD/articles/lidarHD.html
- PDAL / PDAL Wrench remote extraction guide: https://gist.github.com/esgn/4bbf298ad76f4d72e9f3c133cbc96cf1


## First local processing pass

Once a real tile has been downloaded and validated with `validate_lidar_tile.py`, run:

```bash
python3 world-france/scripts/process_lidar_tile.py /path/to/delle.copc.laz --out-dir build/delle
```

Optional: restrict the extraction to a small source-CRS rectangle using PDAL bounds:

```bash
python3 world-france/scripts/process_lidar_tile.py /path/to/delle.copc.laz \
  --bounds "([1000932,1002879],[6717135,6720349])" \
  --resolution 0.5 --out-dir build/delle-centre
```

The script uses PDAL to produce separate COPC subsets for ground (class 2), buildings (class 6), vegetation (classes 3, 4 and 5 separately), and water (class 9), plus a GeoTIFF ground elevation raster. It writes a `processing-report.json` with output sizes and individual command results. The script requires a PDAL build with COPC reader/writer and GDAL writer support.

This is an intermediate data-preparation step only. It deliberately does not convert the building points into roof/wall meshes, does not create Cesium terrain tiles, and does not fabricate façades or textures. Keep the original source CRS and vertical datum recorded; a later conversion stage must explicitly transform horizontal and vertical references before producing Cesium-ready assets. Review the report and inspect the raster and point subsets in a GIS before proceeding.


## Live coverage verification — 21 December 2026

The isolated GitHub Actions preflight successfully queried both catalogues for the Delle area:

- IGN metadata WFS: 11 records returned.
- Theia STAC: 10 records returned.
- After deduplication by the actual COPC filename: **11 unique LiDAR HD COPC tiles**.
- A one-byte HTTP Range request returned **206 Partial Content for all 11/11 unique COPC URLs**. Every response advertised byte-range support.
- The 11 source files reported by Content-Range are approximately 75.8 MB to 135.3 MB each. The 1 km tile `LHD_FXX_1001_6720_PTS_LAMB93_IGN69.copc.laz` is 93,427,423 bytes.
- Metadata for that tile reports 18,372,819 points, publication date 2025-05-20, acquisition date 2022-01-25, mission `22LHDVosgesRH`, horizontal reference LAMB93 (EPSG:2154), and vertical reference IGN69.

This confirms Delle-area catalogue coverage and that the published COPC endpoints respond to range requests. The one-byte probe does **not** validate the complete file or prove PDAL can parse it. The JSON manifests are retained in the GitHub Actions artifact `bazarama-world-delle-ign-coverage` for 14 days:
https://github.com/bazarama-fr/bazarama-fr.github.io/actions/runs/50711992063

The run also confirmed Python syntax for all scripts. It did not download a full point cloud, execute PDAL, create 3D geometry, or deploy anything.

## Remote COPC clip

For a small AOI, use the remote extractor to avoid downloading the entire source tile:

```bash
python3 world-france/scripts/extract_remote_copc.py \
  "https://data.geopf.fr/chunk/telechargement/download/LiDARHD-NUALID/NUALHD_1-0__LAZ_LAMB93_RH_2025-05-20/LHD_FXX_1001_6720_PTS_LAMB93_IGN69.copc.laz" \
  --bounds "([1001200,1001600],[6719300,6719700])" \
  --out build/delle-clip.copc.laz
```

The example bounds are a small EPSG:2154 sample rectangle inside the source tile, not a claim that this exact rectangle covers every landmark or building of interest. Check the tile footprint and inspect the resulting clip before proceeding. After extraction, run `validate_lidar_tile.py`, then `process_lidar_tile.py` on the local clip. The remote extractor requires PDAL COPC support and only requests the spatial subset selected by PDAL.


## Cesium viewer prototype

The isolated mobile viewer source is in `world-france/viewer/index.html`. It expects the following processed files under `world-france/assets/delle/`:

- `terrain-delle.glb`
- `buildings-delle.glb`
- `vegetation-delle.glb`
- `georeference.json`

These files are generated by the processing workflow and retained in its Actions artifact. They are not committed as large binary files and the viewer is not yet deployed to the official BAZARAMA site.

The georeference step combines horizontal Lambert-93 (EPSG:2154) with vertical NGF-IGN69 (EPSG:5720) and transforms to geocentric ECEF (EPSG:4978). For mainland France, IGN identifies RAF20 as the current vertical conversion surface. The workflow refuses to generate a placement manifest if PROJ cannot access the required authoritative operation/grid. See the [IGN conversion-grid documentation](https://geodesie.ign.fr/grilles-de-conversion).

Terrain, buildings and vegetation share the same local Lambert-93 XY origin. Terrain Z is relative to the local IGN69 ground origin; building and vegetation Z values remain absolute IGN69 and the viewer applies the corresponding local vertical shift. The ECEF basis is derived from one-metre projected-axis steps so Lambert-93 grid convergence is represented rather than assuming projected north equals geodetic north.

The viewer is a prototype only. It uses public OpenStreetMap raster tiles and retains provider attribution. It has not yet been tested on the user's Android phone, and no production deployment has been made.


## Multi-plane roof reconstruction prototype

`world-france/scripts/build_roof_facets.py` is the next geometry stage after the diagnostic single-plane analysis. It associates class-6 returns with BD TOPO footprints, repeatedly fits candidate planes with deterministic RANSAC, clips each inlier XY hull to the building footprint, triangulates the clipped patch and exports a separate `roofs-delle.glb`. This is still a first-pass reconstruction: small roof details can be omitted and the report records the number of facets/buildings and residuals. The separate roof mesh is layered over the BD TOPO building volumes in the Cesium viewer.


## Delle end-to-end processing result

Workflow run [50717019574](https://github.com/bazarama-fr/bazarama-fr.github.io/actions/runs/50717019574) completed successfully. Its retained artifact includes:
- 160,801 terrain vertices and 320,000 triangles, with upward-facing normals;
- 1,904 BD TOPO building wall shells from 2,001 features (97 omitted for missing roof height);
- 637 measured roof facets across 192 buildings, derived from 426,467 class-6 points (298,842 associated with building footprints);
- 313 clustered canopy proxies from 228,562 vegetation points;
- a georeference manifest using EPSG:2154 + NGF-IGN69 (EPSG:5720) to geocentric EPSG:4978 via the available official RAF20 operation.

The building footprint query is now restricted to the same 400 m LiDAR sample area (with a small margin), rather than the earlier multi-kilometre query window. This keeps building volumes and measured roof facets spatially coherent with the terrain sample.

A later workflow revision packages the Cesium page and all four GLBs into a standalone viewer bundle artifact. This is a prototype bundle for a static HTTP(S) host, not a production deployment. The processing workflow still runs without deployment permissions.
