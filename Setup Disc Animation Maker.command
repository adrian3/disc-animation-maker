#!/bin/zsh
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
repo_dir="$(cd "$(dirname "$0")" && pwd)"
tools_dir="$repo_dir/local/tools"
cli_dir="$tools_dir/disc-image-studio"
dvd_python="$tools_dir/photo-analysis-venv/bin/python3"
preview_only=false

fail() {
  print -u2 -- "$1"
  exit 1
}

if [[ "${1:-}" == "--preview-only" && $# -eq 1 ]]; then
  preview_only=true
elif (( $# > 0 )); then
  fail "Usage: zsh 'Setup Disc Animation Maker.command' [--preview-only]"
fi

[[ "$(uname -s)" == Darwin ]] || fail "This setup command runs on macOS."

brew_packages=()
if ! command -v python3 >/dev/null || ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
  brew_packages+=(python)
fi
if ! command -v magick >/dev/null; then
  brew_packages+=(imagemagick)
fi
if ! $preview_only && ! command -v cdrecord >/dev/null; then
  brew_packages+=(cdrtools)
fi
if (( ${#brew_packages[@]} )); then
  command -v brew >/dev/null || fail "Install Homebrew from https://brew.sh and run Setup again."
  brew install "${brew_packages[@]}"
fi

if $preview_only; then
  print -- 'Preview is ready. Double-click "Launch Disc Animation Maker.command" to open the app.'
  exit 0
fi

install_encoder() {
  local version=v1.5.0 platform digest archive work_dir
  case "$(uname -m)" in
    arm64)
      platform=osx-arm64
      digest=b7b35f1bd36ee095d703f7bfb7b1e443da83bae7f003a18d131a411dedccd7f9
      ;;
    x86_64)
      platform=osx-x64
      digest=f8eff3d3965da7baa623084ecef14c5d07af11736e99a013b9e341603f525695
      ;;
    *) fail "This Mac architecture is unavailable in the Disc Image Studio release." ;;
  esac
  archive="DiscImageStudio-CLI-$version-$platform.tar.gz"
  work_dir="$(mktemp -d "$tools_dir/.encoder-setup.XXXXXXXX")"
  (
    trap 'rm -rf -- "$work_dir"' EXIT
    cd "$work_dir"
    curl --fail --location --retry 2 --proto '=https' --proto-redir '=https' --output "$archive" \
      "https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/releases/download/$version/$archive"
    printf '%s  %s\n' "$digest" "$archive" | shasum -a 256 --check
    tar -xzf "$archive"
    ./disc-image-studio --help >/dev/null
    mkdir -p "$cli_dir"
    mv LICENSE THIRD-PARTY-NOTICES.txt "$cli_dir/"
    mv disc-image-studio "$cli_dir/"
  )
}

mkdir -p "$tools_dir"
if [[ ! -x "$cli_dir/disc-image-studio" ]]; then
  install_encoder
fi
"$cli_dir/disc-image-studio" --help >/dev/null

if [[ ! -x "$dvd_python" ]]; then
  python3 -m venv "${dvd_python:h:h}"
fi
if ! "$dvd_python" -c 'import numpy, PIL' 2>/dev/null; then
  "$dvd_python" -m pip install numpy Pillow
fi

print -- 'Setup complete. Double-click "Launch Disc Animation Maker.command" to open the app.'
