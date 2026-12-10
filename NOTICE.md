# NOTICE

nanofold — Copyright 2026 Webfold contributors, Apache-2.0 (see LICENSE).

The architecture follows NVlabs/nanolize (Apache-2.0, arXiv 2612.10354, https://github.com/NVlabs/nanolize). No upstream code is copied as of this notice; design credit and the upstream provenance table live in UPSTREAM.md.

The docs site is built with blume (MIT, Copyright Hayden Bleasel, https://github.com/haydenbleasel/blume) and renders the report contracts with blume's reference components (Scalar UI embedding available via blume/reference).

The Rust pipeline invokes Charon and Aeneas as external tools (Apache-2.0/MIT per their upstreams, https://github.com/AeneasVerif/charon, https://github.com/AeneasVerif/aeneas); nanofold vendors neither.
