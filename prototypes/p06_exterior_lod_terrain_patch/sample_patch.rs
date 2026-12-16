/*
Required Notice: Copyright (c) 2026 Max Shpungin (https://github.com/max-shpungin/opencombatsim). Licensed under PolyForm Noncommercial License 1.0.0 (https://polyformproject.org/licenses/noncommercial/1.0.0) for noncommercial purposes; commercial use requires a separate written commercial license from Max Shpungin.
*/
// Read only the visual layers through the project's own OCSWLD03 loader.
use ocs_math::{glam::DVec3, LatLonAlt};
use ocs_world::{TheaterManifest, WorldPack};
use serde_json::json;
use std::{fs, path::Path};

fn main() {
    let dir = Path::new("data/theaters/fulda_gap");
    let index = dir.join("fulda_gap.ocsworld");
    assert!(fs::read(&index).unwrap().starts_with(b"OCSWLD03CDB1"));
    let world = WorldPack::load_from_path(&index).unwrap();
    let manifest = TheaterManifest::from_toml_str(
        &fs::read_to_string(dir.join("TheaterManifest.toml")).unwrap(),
    ).unwrap();
    let r = manifest.airbases.iter().flat_map(|a| &a.runways)
        .find(|r| r.id == "EDGE_10").unwrap();
    let projection = world.manifest.projection();
    let origin = LatLonAlt::from_degrees(r.center_lat_deg, r.center_lon_deg, 0.);
    let (n, e) = projection.lla_to_local_xy(origin);
    let (s, c) = r.heading_deg.to_radians().sin_cos();
    let forward = projection.true_ned_vel_to_tm(origin, DVec3::new(c,s,0.));
    let (dn,de) = (forward.x, forward.y);
    let local = |[north,east]: [f64; 2]| {
        let scale2 = dn*dn + de*de;
        [((east-e)*dn - (north-n)*de)/scale2, ((north-n)*dn + (east-e)*de)/scale2]
    };
    let elev = |x: f64,y: f64| world.terrain.elevation_at(n+dn*y-de*x,e+de*y+dn*x);
    let mut grid = Vec::new();
    let pitch = 25;
    for i in -120..=120 {
        grid.push((-120..=120).map(|j| elev((j*pitch) as f64,(i*pitch) as f64)).collect::<Vec<_>>());
    }
    let mut blocks = Vec::new();
    for prism in &world.buildings.prisms {
        let [x,y] = local(prism.centroid_ned_xy);
        if x.abs().max(y.abs()) > 2800. || prism.footprint_ned_xy.len() < 3 {continue;}
        let outline = prism.footprint_ned_xy.iter().copied().map(local).collect::<Vec<_>>();
        blocks.push(json!({"outline":outline,"height":prism.height_m,"center":[x,y]}));
    }
    eprintln!("{} buildings, center DEM {:.2} m, runway ends {:.2} / {:.2} m",
              blocks.len(),elev(0.,0.),elev(0.,-r.length_m/2.),elev(0.,r.length_m/2.));
    assert!(!blocks.is_empty());
    let data = json!({"grid":grid,"pitch":pitch,"blocks":blocks,"runway":r,
                      "attribution":manifest.attribution});
    fs::write(std::env::args().nth(1).unwrap(),data.to_string()).unwrap();
}
