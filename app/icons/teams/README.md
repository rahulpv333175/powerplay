# Team logo sources

Current franchise SVGs are sourced from IPL's team asset service; exact URLs are in `sources.json`.

The five retired franchises use the actual logos linked from their Wikipedia team pages:

- [Kochi Tuskers Kerala](https://en.wikipedia.org/wiki/Kochi_Tuskers_Kerala): original SVG.
- [Gujarat Lions](https://en.wikipedia.org/wiki/Gujarat_Lions): original PNG, embedded unchanged in a self-contained SVG.
- [Deccan Chargers](https://en.wikipedia.org/wiki/Deccan_Chargers): original PNG, embedded unchanged in a self-contained SVG.
- [Pune Warriors India](https://en.wikipedia.org/wiki/Pune_Warriors_India): original PNG, embedded unchanged in a self-contained SVG.
- [Rising Pune Supergiant](https://en.wikipedia.org/wiki/Rising_Pune_Supergiant): original PNG, embedded unchanged in a self-contained SVG.

These replace the former generic placeholder crests. They use the existing `KTK`, `GL`, `DCH`, `PWI` and `RPS` asset paths. PNG logos retain their original dimensions and aspect ratios. No external image request is needed at runtime. Team logos remain the property of their respective rights holders; these copies identify the franchises in historical cricket content.

`python tools/download_logos.py` refreshes the assets from the recorded URLs and preserves the shared `.svg` paths for PNG sources.
