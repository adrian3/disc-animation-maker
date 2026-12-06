# discprobe-macos extensions

These GPL v3 extensions adapt [discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos) by NaiveTomcat and contributors. Clone upstream into `local/tools/discprobe-macos` to follow the [read-timing examples](../../README.md).

- `geo-cd-support.patch`: apply to `discprobe/geo.py` from inside the upstream checkout with
  `patch discprobe/geo.py < ../../../research/tools/discprobe-extensions/geo-cd-support.patch`
  (CD: 57,624 channel bits per sector, 1-sector reads).
- `geo_ext.py`, `geo_ext_run.py`, `geo_chain.py`: symlink or copy into `discprobe/`.
  - `geo_ext`: ladder fitting DiscImageStudio's cubic-pitch DVD family directly (needs numpy).
  - `geo_chain`: short checked steps for spirals with a wave (DVD-RW), reusing earlier rungs; writes `warp.csv`.

See the [GPL v3 license](../../../LICENSE) and [upstream credits](../../../THIRD_PARTY.md).
