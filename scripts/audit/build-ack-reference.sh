#!/usr/bin/env bash
# Build a generic ACK reference only. No n2f packaging or device operations.
set -euo pipefail

readonly EXPECTED=67fe3c9df146f5752b3cd5c69c8e0460221a8018
readonly LABEL=//common:kernel_aarch64

fail() { printf 'ack-reference: %s\n' "$*" >&2; exit 1; }
usage() {
    printf '%s\n' 'Usage: bash build-ack-reference.sh [--check-only] PINNED_AOSP_KERNEL_ROOT NEW_EVIDENCE_DIR'
    printf '%s\n' 'Expected checkout: android16-6.12-2025-12_r1 (6.12.58), with the release-matched toolchain manifest.'
}

if [[ ${1-} == --help || ${1-} == -h ]]; then usage; exit 0; fi
check_only=0
if [[ ${1-} == --check-only ]]; then check_only=1; shift; fi
if [[ $# -ne 2 ]]; then usage >&2; exit 2; fi
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || fail 'requires an approved x86_64 Linux build host'
for tool in git repo realpath tee; do command -v "$tool" >/dev/null || fail "missing host tool: $tool"; done
src=$(realpath -e -- "$1") || fail 'the kernel checkout does not exist'
out=$(realpath -m -- "$2") || fail 'invalid evidence path'
[[ -d "$src/.repo" && -x "$src/tools/bazel" ]] || fail 'not a synced AOSP kernel repo workspace'
[[ -f "$src/common/arch/arm64/configs/gki_defconfig" ]] || fail 'arm64 GKI configuration is missing'
[[ ! -e "$out" && -d $(dirname -- "$out") ]] || fail 'evidence location must be new and its parent must exist'
actual=$(git -C "$src/common" rev-parse --verify HEAD)
[[ "$actual" == "$EXPECTED" ]] || fail "common checkout is $actual, expected $EXPECTED"
[[ -z $(git -C "$src/common" status --porcelain) ]] || fail 'common checkout is not clean'
(
    cd -- "$src"
    # Check the non-dist target. The dist target can produce generic boot images;
    # this experiment uses only the kernel and its reference build products.
    tools/bazel query "$LABEL"
)
if [[ $check_only == 1 ]]; then
    printf '%s\n' 'Host, pinned common checkout and Kleaf kernel target checks passed; nothing built.'
    exit 0
fi
mkdir -- "$out"
printf '%s\n' "$actual" > "$out/common.commit"
(
    cd -- "$src"
    # Record the actual toolchain/project revisions, not just the common commit.
    repo manifest -r -o "$out/manifest-resolved.xml"
    jobs=${ACK_JOBS:-3}
    [[ "$jobs" =~ ^[1-9][0-9]?$ ]] || fail 'ACK_JOBS must be a positive integer below 100'
    tools/bazel build --jobs="$jobs" "$LABEL"
) 2>&1 | tee "$out/kleaf-build.log"
(
    cd -- "$src"
    tools/bazel cquery --output=files "$LABEL"
) > "$out/kleaf-target-files.txt"
printf '%s\n' 'Generic reference build only. Not a flashable n2f package.'
