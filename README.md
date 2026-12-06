# Disc Animation Maker

Burn a visible picture into the shiny side of a recordable CD or DVD. Start with a PNG or JPEG, or lay the frames of an animated GIF around the disc. The app runs in your browser on a Mac and sends the finished disc image to a connected burner.

<img src="assets/animation_600px_10fps_square.gif" alt="Frames of a walking cat appear around the reflective surface of a burned disc." width="360">

The burner writes a spiral of data. The app arranges that data so parts of the spiral reflect light differently and form a picture. After burning, tilt the **shiny side** under a bright light to see it. The GIF above shows the physical result. A finished disc contains the frames as a circular pattern.

## Before you start

| What you want to do | What you need |
| --- | --- |
| Try the layout and export a picture | A Mac and the preview tools installed by Setup. You can do this without a drive or blank disc. |
| Burn a CD | A Mac, a CD/DVD **writer**, and a blank **80-minute CD-R**. Allow about 2 GB of free disk space. |
| Burn a DVD | A Mac, a DVD **writer** that supports your disc format, and media matching one of the [DVD presets](docs/hardware-and-calibration.md#tested-setups). Allow about 15 GB of free disk space for the image and working files. |

## Install and open

1. Download this project from **Code → Download ZIP** on GitHub and unzip it.
2. Install [Homebrew](https://brew.sh/) if you need it. Then double-click **Setup Disc Animation Maker.command** and wait for it to finish. It uses Homebrew for any missing Python, ImageMagick, and burning tools, then downloads the [Disc Image Studio encoder](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/releases/tag/v1.5.0) for your Mac and installs the DVD Python libraries. Internet access is required for the first setup.
3. Double-click **Launch Disc Animation Maker.command**. The app opens in your browser.

If Finder blocks either command, open Terminal, type `zsh` followed by a space, drag the command file into Terminal, and press Return. To install the preview tools alone, run `zsh "Setup Disc Animation Maker.command" --preview-only` from the extracted project folder.

## Make your first disc

1. Click **Use test pattern** in the app. The rings and spokes make it easy to tell whether the picture lined up. Try your own image after the test disc works.
2. Connect one burner and insert a blank disc. If macOS asks what to do with it, choose **Ignore**.
3. Choose **Output → Burnable disc**. Pick the **Disc type** that matches your blank. For CD-R, choose the measured **Verbatim CD-R (Moser Baer)** preset if you have that media. For another 80-minute CD-R, start with the **80-minute CD-R trial** preset and inspect the result.
4. Click **Check inserted disc**. This checks the drive and media before you spend time generating the image. It can confirm a media match. The physical test burn tells you whether the calibration matches your setup.
5. Click **Make disc image**, then **Burn to disc** and confirm. A CD takes about 10 minutes at 10× on the tested drive. Wait for the app to finish and eject the disc. Hold the shiny side toward a lamp and tilt it until the picture appears.

Once you can see straight spokes, use that preset with your own GIF, PNG, or JPEG on the same drive, disc pack, and speed. For a still image, use the [artwork template](app/static/disc-image-template.png) to see where the hole and writable ring land.

## Do I need to calibrate?

**Start with a preset and one test disc.** The included measurements came from an **HL-DT-ST GX40N Apple USB SuperDrive**. If the drive, media code, disc pack, and write speed match the preset and the spokes look straight, you can keep using it. The app can also try other optical writers that macOS and its burning tool can see. Treat results on another drive or disc pack as a trial.

**Rings with missing, bent, or smeared spokes usually mean the geometry needs calibration.** A blank that fails the media check needs a matching preset before you write it. See the [hardware and calibration guide](docs/hardware-and-calibration.md) for tested CD-R and DVD media, common first-burn failures, and how to measure a new setup.

## What this project adds

- **macOS workflow.** [Disc Image Studio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio) provides the encoder and an experimental macOS CLI. This project connects that CLI to a local browser app with a Finder launcher, disc checks, and burn progress.
- **Calibration.** The app ships with measured presets and a DVD-RW correction table. The [calibration notes and measured results](research/README.md) build on [discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos).
- **Animation.** The app lays out individual GIF frames in sequence around the disc. You can adjust their orientation, spacing, and distance from the center before burning.

Disc Animation Maker uses [GNU GPL v3.0](LICENSE). See the [third-party credits](THIRD_PARTY.md).
