# Licensing and attribution

Port additions are GPL-2.0-or-later. The full GPL version 2 text is in LICENSE. M-Film by HNGSeries is pinned in locks/sources.json; its original notices, LICENSE and THIRD_PARTY.md remain intact in upstream/staging. CHDK is by the CHDK contributors under its supplied GPL notice (COPYING in the staged source). Canon firmware is not included.

M-Film's 53 Pat David film-emulation tables and nine tables derived from Andrea Volpato's spektrafilm profiles are **CC BY-SA 4.0 data**, separate from GPL code. Credit [Pat David](https://patdavid.net), and 'Derived from spektrafilm by Andrea Volpato, https://github.com/andreavolpato/spektrafilm, licensed CC BY-SA 4.0. Modified by the M-Film project.' The original table-generation transformations and notices are documented in upstream THIRD_PARTY.md. This port initially reuses them unchanged. Generated table manifests retain the provenance and checksums. Link: https://creativecommons.org/licenses/by-sa/4.0/.

Film-Luts by Yahia Angelo exports the G'MIC tables; its packaging is MIT. Fetch commit `af957b631a304e6be94778b96cb3395de3438e9f` and check each used table against upstream SHA-256. spektrafilm profiles are pinned at `3bb2c2d2801ff68b92019cf1dbcbb133d60832bc`; no GPL-3.0 spektrafilm program is linked into this port. Its original profile license/changelog must accompany data packages.

Barlow by Jeremy Tribby is SIL OFL 1.1 (`ml-dev/filmos/fonts/OFL.txt`); retain this alongside generated font data. The upstream site also contains Noto Sans Thai under OFL and has its own license. Film names/art are descriptive, with the upstream non-affiliation notice. No new brand assets are substituted.

xPack GNU Arm Embedded GCC and its bundled libraries/tools carry their own licenses in the downloaded distribution; compiler installation is local and is not a firmware runtime dependency. Host Python dependencies are numpy, Pillow, and rawpy, with their upstream licenses retained by their packages. Darkrooms is closed source and has no source/code included here. Its application releases are inventory evidence only.

`third_party/printf` contains the unchanged MIT-licensed mpaland/printf sources at commit `2b2507fbfffe16103d5b97182787b037fbb58cc6` (https://github.com/mpaland/printf). Original LICENSE is adjacent. Copied while preparing CHDK bounded formatting compatibility; not linked yet.
