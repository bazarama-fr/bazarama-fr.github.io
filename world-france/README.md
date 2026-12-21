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

It requests WFS GetCapabilities, discovers advertised LiDAR-HD tile/metadata layers, then asks for feature counts inside a small Delle bounding box. It uses only Python's standard library and does not download any point-cloud data. Save the JSON output with the prototype's source manifest. A positive feature count is only a catalogue hit: the selected tile's download URL, file integrity, CRS, date and licence still need independent validation. A zero result or WFS exception is not proof of no coverage; inspect the current IGN download catalogue as a second path.

**Current research warning:** IGN's WFS layer names have changed over time. An IGN staff reply reported the four `IGNF_*‑LIDAR-HD:dalle` layers in late 2025, while later 2026 community reports describe layer disappearance and metadata-layer workarounds. The newer `IGNF_LIDAR-HD_METADONNEE:metadata` layer has been reported as a working metadata route, but its schema and current availability must be checked live. Treat GetCapabilities as the runtime source of truth; do not hard-code an old layer name or claim Delle coverage until the script has actually been run and returned metadata inspected.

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
