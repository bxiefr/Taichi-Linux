#!/usr/bin/env bash
# Usage: build-aur-repo.sh <repo_dir> <list_file>
# Builds AUR packages listed in <list_file> into a local pacman repo.
set -euo pipefail

REPO_DIR="$1"
LIST="$2"
WORK=/tmp/aur-work
RETRIES=6

mkdir -p "$REPO_DIR" "$WORK"
id builder >/dev/null 2>&1 || useradd -m builder
echo 'builder ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/builder
chmod 0440 /etc/sudoers.d/builder
chown -R builder:builder "$WORK"

# Download sources with retries. Some hosts (e.g. salsa.debian.org) generate
# archives on the fly and sometimes cut the transfer short, so we verify that
# checksums pass AND that every source archive can be listed completely.
fetch_sources() {
  local dir="$1" n
  for n in $(seq 1 "$RETRIES"); do
    echo "==> Fetching sources (attempt $n/$RETRIES)"
    if sudo -u builder bash -c "cd '$dir' && makepkg --verifysource --skippgpcheck" \
       && check_archives "$dir"; then
      return 0
    fi
    echo "==> Source download failed or is truncated; cleaning and retrying"
    find "$dir" -maxdepth 1 -type f \( -name '*.tar.*' -o -name '*.tgz' -o -name '*.zip' \) -delete
    sleep $((n * 5))
  done
  return 1
}

check_archives() {
  local dir="$1" f
  for f in "$dir"/*.tar.* "$dir"/*.tgz; do
    [ -e "$f" ] || continue
    bsdtar -tf "$f" >/dev/null 2>&1 || { echo "Truncated archive: $f"; return 1; }
  done
  return 0
}

while IFS= read -r line || [ -n "$line" ]; do
  line="${line%%#*}"
  pkg="$(echo "$line" | xargs || true)"
  [ -n "$pkg" ] || continue

  echo "=== Building AUR package: $pkg ==="
  dir="$WORK/$pkg"
  rm -rf "$dir"
  sudo -u builder git clone --depth 1 "https://aur.archlinux.org/${pkg}.git" "$dir"

    if [ "$pkg" = "calamares" ]; then
    echo "--- calamares PKGBUILD: cmake/modül ayarları ---"
    grep -n -i -E "SKIP_MODULES|cmake|packagechooser" "$dir/PKGBUILD" || true
    sudo -u builder sed -i -E '/^[[:space:]]*packagechooser[[:space:]]*$/d' "$dir/PKGBUILD"
    echo "--- yama sonrası ---"
    grep -n -i "packagechooser" "$dir/PKGBUILD" || true
  fi
  
  fetch_sources "$dir"

  sudo -u builder bash -c "cd '$dir' && MAKEFLAGS=-j\$(nproc) makepkg -s --noconfirm --needed --skippgpcheck"

  cp "$dir"/*.pkg.tar.* "$REPO_DIR"/
  rm -f "$REPO_DIR/taichi-local.db"* "$REPO_DIR/taichi-local.files"*
  repo-add "$REPO_DIR/taichi-local.db.tar.gz" "$REPO_DIR"/*.pkg.tar.*

  if [ "$pkg" = "calamares" ]; then
    if bsdtar -tf "$dir"/calamares-[0-9]*.pkg.tar.* | grep -q packagechooser; then
      echo "OK: packagechooser modulu pakette var"
    else
      echo "::warning::packagechooser modulu calamares paketinde YOK"
    fi
  fi

  pacman -U --noconfirm --needed "$dir"/*.pkg.tar.*
done < "$LIST"
