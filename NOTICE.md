# Notices and third-party licenses

This repository contains configuration, patches, scripts and web assets that build on the following projects:

## Halcyon

- Source: https://github.com/Skyrayss/halcyon
- Base commit used for patches: `1416947217f53ec5cb2c674aaba0964e45ac8bb2`
- License: MIT (see `LICENSE`)
- Copyright: skyrayss and the Halcyon contributors.

## PolyStrata / Strata

- Source: https://github.com/simplexai-labs/PolyStrata
- Web chat assets adapted from tag `v0.2.19-poly.1`, commit `d1f711e11651ef1ff6824af33cf896534120bd17`.
- License: MIT (see `LICENSE`)
- Copyright: Niko1221, VecSzn and the Strata / PolyStrata contributors.

The original web chat files were copied from the tag above and renamed under `web/stc-*` so they can be served next to the newer Halcyon monitor pages. Local changes:

- flattened asset paths and removed vendor subdirectory nesting;
- merged the original 268-key chat catalogs into the Halcyon locale files;
- default UI language set to Chinese (`zh`);
- default API key set to `local` for the default local server configuration.

## KaTeX

- Source: https://github.com/KaTeX/KaTeX
- Files: `web-overlay/terminal/serve/web/stc-katex.min.js`, `stc-katex.min.css`, and `web/fonts/KaTeX_*.woff2`.
- License: MIT
- Copyright (c) 2013-2020 Khan Academy and other contributors.

## Qwen4-35B-A3B model files

Model weights, tokenizer data and optional projector files are not included in this repository. They remain governed by their own upstream licenses and terms.

## Fonts

Outfit font files are part of PolyStrata/Halcyon (SIL Open Font License 1.1) and are not duplicated here; they are served from the existing Halcyon `web/fonts/` directory.
