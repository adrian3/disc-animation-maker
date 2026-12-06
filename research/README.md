# Read-timing calibration

A disc burner writes along a spiral. To place a visible mark at a particular angle and radius, the encoder needs a model that maps each sector to that position. Small geometry errors accumulate over many turns, so a test pattern with straight spokes is a practical way to check a calibration.

## Calibrate a new media pack

1. Record the drive model and firmware, media format and manufacturer code, and the write speed you plan to use. Burn a full test disc from that pack. An ordinary data burn can supply readable sectors for a timing measurement.
2. Use [discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos) to check whether the drive reads at a constant angular velocity and whether reads can bypass its cache. With those conditions met, measure the time when each read completes. Its phase gives the angle of the end of the read block.
3. Fit the unwrapped angles to the geometry expected by Disc Image Studio. See the [CD timing run](experiments/calibration/cd-04-80min/README.md) for the single-sector CD workflow and the [DVD-R timing run](experiments/dvd/dvd-06-random-control-dvd-r/README.md) for DVD. The [discprobe extensions](tools/discprobe-extensions/README.md) cover CD sectors, cubic pitch, and residual measurements.
4. Generate and burn a simple pattern with rings and spokes using the fitted geometry, the same drive, and the same speed. Rings check radial placement. Straight spokes check angular alignment. For the CMCW03 DVD-RW, an additional radius-dependent rotation corrected the residual wave in the spokes.

For a single-layer DVD, run the following from a discprobe-macos checkout. Replace `disk10` with the ID from the list. Confirm the timing result shows steady rotation and usable uncached reads before running the geometry fit. Replace the summary path in the last command with the one printed by `geo`.

```sh
python3 -m discprobe list
python3 -m discprobe timing --drive disk10 --speed 5540 --reps 24 --host-delay-ms 100
python3 -m discprobe geo --drive disk10 --speed 5540 --reps 24 --max-targets 22 --host-delay-ms 100
python3 -m discprobe disexport --geo results/geo-run/summary.json --output dvd-preset.json
```

For a CD, first apply the [CD geometry patch](tools/discprobe-extensions/README.md). The [working CD settings](experiments/calibration/cd-04-80min/README.md#drive-timing-measurement) cover read speed, sector size, and conversion to the app's CD convention. If discprobe cannot establish steady rotation or uncached reads on your drive, try [Disc Image Studio's photo-based method](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/blob/main/docs/CALIBRATION_TUTORIAL.md).

## Results

| Experiment | Result and evidence |
| --- | --- |
| CD-R, Moser Baer | [Measured preset and spoke confirmation](experiments/calibration/cd-05-measured/README.md). Earlier photo calibration was limited by contrast. |
| DVD-R, RITEKF1 | [Measured geometry and write-safe recipe](experiments/dvd/dvd-08-measured-writesafe/README.md). The [data control](experiments/dvd/dvd-06-random-control-dvd-r/README.md) helped isolate the write failure to picture data. |
| DVD-RW, CMCW03 | [Wave correction and two-sign spoke test](experiments/dvd/dvd-10-rw-warped-spokes/README.md). The [burn photograph](images/dvd-rw-calibration.jpg) shows the straight dashed set. |
| DVD+R, CMC MAG M01 | [Dark-area write-safe tests](notes/dvd-plus-r-write-safe.md) and [tone-grid experiment](experiments/dvd/dvd-16-plus-r-tone-grid/README.md). |
| DVD+R DL, CMC MAG D03 | [Layer-0 geometry, fixed layer break, and readback](experiments/dvd/dl-corrected-prototype/README.md). |

Preset JSON, timing CSVs, and verification summaries provide the parameters and measurements behind the results. To make a new test with the app, follow the [first-disc guide](../README.md#make-your-first-disc).
