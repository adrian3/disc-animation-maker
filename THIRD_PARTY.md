# Third-party credits and notices

- [Disc Image Studio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio), by JiaFeiMiao-K-Cat and contributors, supplies the CD and DVD encoding and track preview CLI. Install the upstream release separately. The [write-safe proposal](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/pull/188) by tongelberkay informed the level-2 byte substitutions in `app/disc_tools.py`.
- [discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos), by NaiveTomcat and contributors, supplies the read-timing measurement tools. The [local extensions](research/tools/discprobe-extensions/) adapt its geometry ladder for CD sectors and DVD pitch variations. The patch records the changes to upstream `discprobe/geo.py`; the complete upstream project and its license are available from its repository.

Both upstream projects use GPL v3. See [LICENSE](LICENSE) for the license shipped with Disc Animation Maker.
