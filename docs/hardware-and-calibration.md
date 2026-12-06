# Hardware and calibration

## What a disc preset matches

A preset combines the disc format, media maker or code, write speed, and the measured shape of the written spiral. The first three help you choose a starting point. The shape can vary across drives and disc packs, including discs with the same brand on the package. During a check, the app reads the media type, blank status, and maker information that the drive reports. The check cannot measure the shape of the spiral on a blank disc.

### Tested setups

The drive for these measurements was the **HL-DT-ST GX40N Apple USB SuperDrive**.

| Blank media | Code reported by the drive | Speed | Notes |
| --- | --- | --- | --- |
| Verbatim 80-minute CD-R | Moser Baer | 10× | The simplest tested setup. The disc is recorded as a CD audio track whose physical pattern is the artwork. |
| Memorex DVD-R | RITEKF1 | 4× | The preset limits long, uniform dark patterns that caused write errors. |
| Memorex DVD-RW | CMCW03 | 4× | The preset corrects a wave in the spiral. Burning a previously written disc with this preset erases it. |
| Memorex 16× DVD+R | CMC MAG M01 | 4× | The preset also worked with mostly dark artwork. |
| Verbatim DVD+R DL | CMC MAG D03 | 4× | Full or half-width image on layer 0. Start with a single-layer disc if you have one. The half-width recipe uses filler for layer 1 in a fresh download. |

The **80-minute CD-R trial** uses the Verbatim AZO 43438 geometry measured upstream and accepts a blank 80-minute CD-R for a test. CD-RW, DVD+RW, and Blu-ray have no presets in this app. A DVD drive may also write CD-R. Check its supported formats or look for the drive in macOS **System Information → Disc Burning**.

## If your first burn goes wrong

| What you see | What to try |
| --- | --- |
| **The burner wasn't found** | Connect one writable drive, then check **System Information → Disc Burning**. If a SuperDrive does not respond through a hub, try connecting it directly to the Mac using a compatible adapter. [Apple's SuperDrive connection guide](https://support.apple.com/en-us/102181) covers the supported connections. |
| **Can't burn** with a media or maker mismatch | Use the reported media type and maker code to pick a match from the table. If there is no matching DVD preset, measure that media before trying to build or burn its picture. |
| **The disc isn't blank** | Insert a new blank. DVD-RW can be erased through its matching preset. Confirm the erase only for a disc whose contents you can discard. |
| **Burn succeeded, but the disc looks empty** | Turn the disc over and tilt its shiny side under an angled lamp. A simple, high-contrast pattern makes it easier to see a faint result. |
| **Rings are visible, but the spokes curve, break up, or disappear** | Use the same speed and check the media code. If the preset is a trial or came from a different drive or pack, calibrate that setup. |
| **The write itself failed** | Open the generated job with **Show in Finder** and check `burn.log`. Try a fresh disc that matches the preset. If an ordinary data disc writes on the same drive and media, the picture data may be the limiting factor. See the [write-safe tests](../research/notes/dvd-plus-r-write-safe.md). |

Burn images and logs are saved under `local/disc-output/`. Copy any jobs you want to keep. The app prunes older successful image builds as you create new ones.

## Calibrate a different drive or disc pack

1. Record the drive model and firmware, the media code, and the write speed you will use. Keep those constant during the test.
2. Measure the spiral. The [Disc Image Studio calibration tutorial](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/blob/main/docs/CALIBRATION_TUTORIAL.md) covers its photo-based method. The [read-timing workflow](../research/README.md) is an alternative for drives that can read at constant angular velocity and bypass their cache. Read timing uses a previously burned disc from the same pack.
3. Add the result to [the app's preset catalog](../app/disc-presets.json), using the entry for the same media format as a starting point. Keep the media type and maker checks specific to your blank, give the new entry its own `id`, and copy the measured geometry fields. An experimental preset should have `"calibrated": false` until you have confirmed its pattern. Restart the app to load it.
4. Burn the built-in test pattern with the new preset. Use straight, aligned spokes and round rings as the check before spending a disc on finished artwork.

If you share a preset, include the drive, firmware, exact media code, write speed, and a photo of what the test burn produced. This gives other readers enough information to try it on their own hardware.
