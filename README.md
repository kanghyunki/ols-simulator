# OLS Simulator

**English** · [한국어](README.ko.md)

See an airport's **ICAO Annex 14 obstacle limitation surfaces (OLS)** in 3D, on real terrain and buildings, right in the browser. Extend a runway or add a parallel one and watch the surfaces move, then check which hills and buildings break through.

**▶ Live: https://ols-simulator.vercel.app**: no install, free sign-in with Google.

![OLS over the terrain at Goroka, Papua New Guinea](public/product/ols-desktop.jpg)

## What it does

- **Annex 14 OLS geometry**: runway strip, approach, take-off climb, transitional, inner horizontal and conical, plus the OFZ (inner approach, inner transitional, balked landing). For several runways it combines them into the lowest governing surface.
- **Penetration check against real ground**: GEDTM30 bare-earth terrain (30 m) and OpenStreetMap buildings. Anything above the surface turns red, and hovering shows the clearance.
- **Planning scenarios**: drag a runway end to extend it, or add a parallel runway. Compare against the existing OLS (orange).
- **Instrument procedures in 3D**: ILS approaches and missed approaches from the AIP, with aircraft animation. The path shifts when you extend the runway.

  ![Flight procedures](public/product/fps-desktop.jpg)

- **Aircraft noise (Lden) contours**: ICAO Doc 9911 / ECAC Doc 29 segmentation with ANP v2.3 NPD data.

  ![Noise contours](public/product/noise-desktop.jpg)

- **Airports**: Korea (Incheon, Gimpo, Jeju, Gimhae …), Papua New Guinea, Japan, China and more. Threshold data comes from each country's AIP where available. Where the AIP is missing, the app marks the value as *assumed*.
- **Languages**: English and Korean (🌐 button). Works on a phone too.

Quick links: [Port Moresby (PNG)](https://ols-simulator.vercel.app/#PMIA) · [Incheon + ILS](https://ols-simulator.vercel.app/?proc=all#ICN) · [Gimpo](https://ols-simulator.vercel.app/?proc=all#RKSS) · [Jeju](https://ols-simulator.vercel.app/?proc=all#RKPC)

## Run locally

You need Node.js 22 or later.

```bash
npm install
npm run dev     # http://localhost:3000
```

Type check: `npx tsc --noEmit -p .` · Build: `npm run build`

Stack: Next.js · React · three.js. The surface math lives in [`src/lib/ols-engine.js`](src/lib/ols-engine.js) and the airport registry in [`src/data/airports.js`](src/data/airports.js).

## Not for operational use

This is a planning and visualisation aid. Surfaces, terrain and procedures are approximations. Do not use them for aeronautical studies, obstacle approvals or flight operations without checking against official sources.

## Data and licences

The code is under the [MIT](LICENSE) licence. The bundled data keeps its own licence:

- Terrain: GEDTM30, © OpenGeoHub / OpenLandMap, CC BY 4.0
- Buildings and roads (`public/data`): © OpenStreetMap contributors, ODbL
- Imagery: Esri World Imagery (display only)
- Noise: ANP v2.3 (EUROCONTROL / EASA)
- Runway thresholds and procedures: national AIPs (each airport's note names its source)

The Korean README ([README.ko.md](README.ko.md)) has the full feature-to-file map and the data sources.

---

Built with [Claude Code](https://claude.com/claude-code). If it's useful to you, a ⭐ helps others find it.
