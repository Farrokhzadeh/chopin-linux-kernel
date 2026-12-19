#!/usr/bin/env bash

set -Eeuo pipefail
source "$(dirname "$0")/lib.sh"

require_command git

mkdir -p "$WORK_ROOT"

if [[ ! -d "$KERNEL_DIR/.git" ]]; then
    git clone --depth 1 --single-branch --branch "$KERNEL_BRANCH" \
        "$KERNEL_REPO" "$KERNEL_DIR"
    # A shallow clone contains only the branch tip. If upstream advances,
    # fetch the locked source in the new clone only. Never reset a worktree.
    if [[ "$(git -C "$KERNEL_DIR" rev-parse HEAD)" != "$KERNEL_REVISION" ]]; then
        git -C "$KERNEL_DIR" fetch --no-tags --depth 1 origin "$KERNEL_REVISION"
        git -C "$KERNEL_DIR" checkout --detach "$KERNEL_REVISION"
    fi
fi

actual_commit="$(git -C "$KERNEL_DIR" rev-parse HEAD)"
[[ "$actual_commit" == "$KERNEL_REVISION" ]] || \
    die "kernel HEAD is $actual_commit; expected $KERNEL_REVISION"

if [[ ! -x "$TOOLCHAIN_DIR/bin/clang" ]]; then
    git clone --depth 1 --single-branch --branch "$TOOLCHAIN_BRANCH" \
        "$TOOLCHAIN_REPO" "$TOOLCHAIN_DIR"
fi

# Later patches can replace earlier hunks (charger policy and clock muxes).
# Check the applied prefix in reverse on private copies of the affected
# files. Never reverse a live checkout or write to its index.
patches=("$PROJECT_ROOT"/patches/*.patch)
scratch="$(mktemp -d)"
trap 'rm -rf -- "$scratch"' EXIT
# Isolate git apply even when TMPDIR is inside another Git checkout.
git -C "$scratch" init --quiet
git -C "$KERNEL_DIR" apply --numstat "${patches[@]}" | cut -f3 | sort -u > "$scratch/paths"
while IFS= read -r path; do
    if [[ -f "$KERNEL_DIR/$path" ]]; then
        mkdir -p "$scratch/$(dirname "$path")"
        cp -- "$KERNEL_DIR/$path" "$scratch/$path"
    fi
done < "$scratch/paths"

pending=${#patches[@]}
for ((i=pending-1; i>=0; i--)); do
    if git -C "$scratch" apply --reverse "${patches[i]}" 2>/dev/null; then
        printf 'Patch already applied: %s\n' "$(basename "${patches[i]}")"
    elif (( pending == i + 1 )); then
        pending=$i
    else
        die "inconsistent patch series at $(basename "${patches[i]}")"
    fi
done

# Check the whole series on the copies before modifying kernel sources.
for patch_file in "${patches[@]}"; do
    git -C "$scratch" apply "$patch_file"
done
for patch_file in "${patches[@]:pending}"; do
    git -C "$KERNEL_DIR" apply "$patch_file"
done

printf 'Kernel source: %s (%s)\n' "$KERNEL_DIR" "$actual_commit"
printf 'Toolchain:     %s\n' "$TOOLCHAIN_DIR"

