#!/bin/bash
# jdub-setup.sh - set JDUB up on this computer from the release folder this file is in, with nothing fetched.
# Usage: bash jdub-setup.sh [--check] [--no-seed] [--prefix DIR] [--bin DIR] [--config DIR] [--arch ARCH] [--key FILE] [--fingerprint HEX] [--allow-unsigned] [--folder DIR] [--remove]
#   (no option)        check every file of the folder and this computer, put the program in ~/.local/share/jdub, the jdub command in ~/.local/bin, and load the seed
#   --check            only look: check the folder and the computer, say what would be done, change nothing (exit status 0 when it can be installed)
#   --no-seed          install the program and leave the seed alone (run this again later to load it)
#   --prefix DIR       where the program goes (default: ~/.local/share/jdub); each version has its own folder there and `current` points at one
#   --bin DIR          where the jdub command goes (default: ~/.local/bin)
#   --config DIR       where YOUR configuration lives (default: ~/.config/jdub); the jdub command points JDUB_CONFIG_DIR there, and an update never touches it
#   --arch ARCH        which seed to load: amd64 or arm64 (default: this computer's)
#   --key FILE         a release key you trust: SHA256SUMS must be signed with it, and not with the key in the folder (needs OpenSSL)
#   --fingerprint HEX  the fingerprint of the key in the folder as the publisher gave it apart from the release (16 digits or more)
#   --allow-unsigned   install a release that is not signed (for a test build; the checksums then say the files are whole, not who made them)
#   --folder DIR       the release folder (default: the folder this file is in)
#   --remove           take the program and the command away; your configuration, your clusters and the seed are kept
# Exit status: 0 done (or, with --check, ready); 1 stopped because a check failed or a step did not work, with the reason and what was left changed; 2 an option it does not know.
# What it changes: nothing until every file has been checked. Then, under --prefix, --bin and ~/.jdub only: it never uses root and never touches the network.
# Needs: bash, tar, gzip, awk, sha256sum (or shasum), Python 3.10 or newer (JDUB itself needs it), and OpenSSL to check a signature. Loading the seed needs Docker or Podman.
# Guide for the person running it: docs/INSTALLATION.md. What was and was not tried: docs/dev/RELEASE.md.
set -euo pipefail
SELF="$(readlink -f "${BASH_SOURCE[0]}")"
FOLDER="$(dirname "$SELF")"
CHECK=0 SEED=1 REMOVE=0 UNSIGNED=0 KEYFILE="" FINGERPRINT="" ARCH="" ISSUES=0 CHANGED=0 STAGE="" PLAN="" VERSION="" PROGRAM="" PROGRAM_SHA="" SEEDJSON="" SEEDJSON_SHA="" SCANNED=yes TOOLS_FILE=""
PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}/jdub"
BIN="$HOME/.local/bin"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/jdub"
STATE="${JDUB_STATE_DIR:-$HOME/.jdub}"
MARK="made by jdub-setup.sh; jdub-setup.sh --remove takes it away"
NAME_OK='^[A-Za-z0-9][A-Za-z0-9._+-]*$'

# say - print one line on the terminal.
#   Inputs:  the words of the line.
#   Returns: 0.
#   Calls:   printf.
say() { printf '%s\n' "$*" >&2; }

# ok - report a check that passed.
#   Inputs:  the words of the line.
#   Returns: 0.
#   Calls:   say.
ok() { say "  ok    $*"; }

# note - report something to know that does not stop the setup.
#   Inputs:  the words of the line.
#   Returns: 0.
#   Calls:   say.
note() { say "  note  $*"; }

# bad - report a requirement that is not met; the run goes on to name every one and then stops.
#   Inputs:  the words of the line.
#   Returns: 0; counts the problem in ISSUES.
#   Calls:   say.
bad() { say "  STOP  $*"; ISSUES=$((ISSUES + 1)); }

# stop - end the run with a reason, and say what is left changed.
#   Inputs:  the words of the reason.
#   Returns: does not return; exit status 1.
#   Calls:   say.
stop() {
    say "STOP: $*"
    if [ "$CHANGED" = 0 ]; then say "Nothing on this computer was changed."; else say "Some steps were done before this one; running this again continues from here."; fi
    exit 1
}

# cleanup - remove what the run made for itself (the folder where the seed was put together, and the plan); runs when the script ends, however it ends.
#   Inputs:  STAGE and PLAN.
#   Returns: 0.
#   Calls:   rm.
cleanup() {
    if [ -n "$STAGE" ] && [ -d "$STAGE" ]; then rm -rf "$STAGE"; fi
    if [ -n "$PLAN" ]; then rm -f "$PLAN" "$PLAN.arches"; fi
}

# hash_of - the SHA-256 of a file.
#   Inputs:  $1 the file.
#   Returns: 0; prints the 64 hex digits.
#   Calls:   sha256sum or shasum, cut.
hash_of() { if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi; }

# quote - write a word so that a shell reads it back as it is.
#   Inputs:  $1 the word.
#   Returns: 0; prints it in single quotes.
#   Calls:   printf.
quote() { local word="${1//\'/\'\\\'\'}"; printf "'%s'" "$word"; }

# usage - print the header of this file, which says what the options are.
#   Inputs:  this file.
#   Returns: 0.
#   Calls:   awk.
usage() { awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$SELF"; }

# parse - read the options.
#   Inputs:  the words after the program name.
#   Returns: 0; sets the settings the options name. An option it does not know ends the run with status 2.
#   Calls:   usage, say.
parse() {
    while [ $# -gt 0 ]; do
        case "$1" in
            --check) CHECK=1 ;;
            --no-seed) SEED=0 ;;
            --allow-unsigned) UNSIGNED=1 ;;
            --remove) REMOVE=1 ;;
            --prefix|--bin|--config|--arch|--key|--fingerprint|--folder)
                [ $# -ge 2 ] || { say "jdub-setup: $1 needs a value"; exit 2; }
                case "$1" in
                    --prefix) PREFIX="$2" ;; --bin) BIN="$2" ;; --config) CONFIG="$2" ;; --arch) ARCH="$2" ;;
                    --key) KEYFILE="$2" ;; --fingerprint) FINGERPRINT="$2" ;; --folder) FOLDER="$(cd "$2" && pwd)" ;;
                esac
                shift ;;
            -h|--help) usage; exit 0 ;;
            *) say "jdub-setup: I do not know the option $1 (--help lists them)"; exit 2 ;;
        esac
        shift
    done
}

# machine_arch - say which processor family this computer has, in the words release files use.
#   Inputs:  --arch, else uname.
#   Returns: 0; prints amd64 or arm64, or what uname said when it is neither.
#   Calls:   uname.
machine_arch() {
    if [ -n "$ARCH" ]; then printf '%s' "$ARCH"; return 0; fi
    case "$(uname -m)" in x86_64|amd64) printf amd64 ;; aarch64|arm64) printf arm64 ;; *) uname -m ;; esac
}

# check_computer - look at what this computer must have before anything is done.
#   Inputs:  nothing.
#   Returns: 0; reports each result. A missing program or a Python older than 3.10 is a problem; no Docker or Podman is a note, because only the seed needs one.
#   Calls:   command, python3, bad, ok, note.
check_computer() {
    local tool
    for tool in tar gzip awk cut sed mktemp; do command -v "$tool" >/dev/null 2>&1 || bad "$tool is not installed, and this program needs it."; done
    command -v sha256sum >/dev/null 2>&1 || command -v shasum >/dev/null 2>&1 || bad "neither sha256sum nor shasum is installed, so the files cannot be checked."
    if command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then ok "Python $(python3 -c 'import platform; print(platform.python_version())') is here."
    else bad "Python 3.10 or newer is needed (python3) and was not found."; fi
    if command -v docker >/dev/null 2>&1 || command -v podman >/dev/null 2>&1; then ok "a container runtime is installed."
    else note "no Docker or Podman is installed: the program can be set up, but loading the seed and making a cluster need one."; fi
}

# check_signature - say who signed SHA256SUMS, as far as this computer can tell.
#   Inputs:  SHA256SUMS.sig and cosign.pub in the folder; --key, --fingerprint and --allow-unsigned.
#   Returns: 0; reports ok, a note or a problem. cosign signs with ECDSA over SHA-256, which OpenSSL verifies with no network.
#   Calls:   hash_of, cut, tr, base64, openssl, mktemp, rm, bad, ok, note.
check_signature() {
    local pub="${KEYFILE:-$FOLDER/cosign.pub}" print want tmp
    if [ ! -f "$FOLDER/SHA256SUMS.sig" ]; then
        if [ "$UNSIGNED" = 1 ]; then note "SHA256SUMS is not signed (allowed by --allow-unsigned): the checksums say the files are whole, not who made them."
        else bad "SHA256SUMS is not signed (SHA256SUMS.sig is not here). A test build can be installed with --allow-unsigned."; fi
        return 0
    fi
    if [ ! -f "$pub" ]; then bad "the signature is here and the key is not ($pub): download every file of the release."; return 0; fi
    print="$(hash_of "$pub" | cut -c1-16)"
    if [ -n "$FINGERPRINT" ]; then
        want="$(printf %s "$FINGERPRINT" | tr 'A-F' 'a-f' | tr -d ': ')"
        case "$want" in *[!0-9a-f]*) bad "--fingerprint takes hex digits (16 or more)."; return 0 ;; esac
        [ "${#want}" -ge 16 ] || { bad "--fingerprint takes 16 hex digits or more."; return 0; }
        if [ "$(hash_of "$pub" | cut -c1-"${#want}")" != "$want" ]; then
            bad "the key in this folder has the fingerprint $print, not $FINGERPRINT: do not trust this release until they agree."; return 0
        fi
    fi
    if ! command -v openssl >/dev/null 2>&1; then
        if [ "$UNSIGNED" = 1 ]; then note "OpenSSL is not installed, so the signature was not checked (allowed by --allow-unsigned)."; else bad "OpenSSL is needed to check the signature and is not installed (--allow-unsigned goes on without checking)."; fi
        return 0
    fi
    tmp="$(mktemp)"
    if base64 -d < "$FOLDER/SHA256SUMS.sig" > "$tmp" 2>/dev/null && openssl dgst -sha256 -verify "$pub" -signature "$tmp" "$FOLDER/SHA256SUMS" >/dev/null 2>&1; then
        if [ -n "$KEYFILE" ] || [ -n "$FINGERPRINT" ]; then ok "SHA256SUMS is signed with the key you trust (fingerprint $print)."
        else note "SHA256SUMS is signed with the key in this folder (fingerprint $print). That key came with the files, so it proves nothing about who made them: compare the fingerprint with the one the publisher gave you apart from the release, or run again with --fingerprint $print"; fi
    else bad "the signature SHA256SUMS.sig does not match SHA256SUMS and the key ${KEYFILE:-in this folder}: the folder is not what was signed."; fi
    rm -f "$tmp"
}

# verify_folder - check every file of the folder against SHA256SUMS, and who signed the list.
#   Inputs:  the folder.
#   Returns: 0; reports each result. A missing or changed file, a name that could leave the folder, or a signature that does not match is a problem.
#   Calls:   awk, grep, sha256sum or shasum, check_signature, bad, ok, note, say.
verify_folder() {
    local got
    if [ ! -f "$FOLDER/SHA256SUMS" ]; then bad "SHA256SUMS is not in $FOLDER: this is not a whole release (download every file of the release into one folder)."; return 0; fi
    if awk '{ print $2 }' "$FOLDER/SHA256SUMS" | grep -qv "$NAME_OK"; then bad "SHA256SUMS names a file that is not a plain file name of this folder."; return 0; fi
    check_signature
    say "  ...   checking every file against SHA256SUMS (it reads the whole folder, a minute or two for a large seed)"
    if command -v sha256sum >/dev/null 2>&1; then got="$(cd "$FOLDER" && sha256sum -c --quiet SHA256SUMS 2>&1 || true)"; else got="$(cd "$FOLDER" && shasum -a 256 -c SHA256SUMS 2>&1 | grep -v ': OK$' || true)"; fi
    if [ -z "$got" ]; then ok "every file listed in SHA256SUMS is here and whole."
    else bad "files that do not match SHA256SUMS (damaged, incomplete or changed): $(printf '%s\n' "$got" | head -n 6 | tr '\n' ' ')"; fi
    for got in RELEASE.json jdub-setup.sh; do awk -v f="$got" '$2 == f { found = 1 } END { exit !found }' "$FOLDER/SHA256SUMS" || bad "$got is not listed in SHA256SUMS."; done
}

# read_plan - read RELEASE.json, which the checks have shown is the one that was signed or at least whole, into the settings of this run.
#   Inputs:  RELEASE.json; the processor family.
#   Returns: 0; sets VERSION, PROGRAM, PROGRAM_SHA, SEEDJSON, SEEDJSON_SHA, SCANNED, TOOLS_FILE (empty when the release has no tools file) and writes the plan, one line to a file of the seed (file NAME HASH BYTES PART...) in PLAN.
#   Calls:   python3, mktemp, grep, awk, hash_of, safe_archive, bad.
read_plan() {
    local kind a b arches=""
    PLAN="$(mktemp)"
    python3 - "$FOLDER/RELEASE.json" "$1" > "$PLAN" <<'PY' || { bad "RELEASE.json cannot be read."; return 0; }
import json, sys
made = json.load(open(sys.argv[1], encoding="utf-8"))
print("version", made["version"])
print("program", made["program"]["name"], made["program"]["sha256"])
if made.get("tools"):
    print("tools", made["tools"]["name"])
for entry in made["seeds"]:
    print("arch", entry["arch"])
    if entry["arch"] == sys.argv[2]:
        print("seedjson", entry["manifest"]["name"], entry["manifest"]["sha256"])
        print("scanned", "yes" if (entry.get("assurance") or {}).get("scanned") else "no")
        for name, item in sorted(entry["files"].items()):
            print("file", name, item["sha256"], item["bytes"], *[part["name"] for part in item["parts"]])
PY
    while read -r kind a b _; do
        case "$kind" in
            version) VERSION="$a" ;;
            program) PROGRAM="$a"; PROGRAM_SHA="$b" ;;
            seedjson) SEEDJSON="$a"; SEEDJSON_SHA="$b" ;;
            scanned) SCANNED="$a" ;;
            tools) TOOLS_FILE="$a" ;;
            arch) arches="$arches $a" ;;
        esac
    done < "$PLAN"
    printf '%s' "$arches" > "$PLAN.arches"
    printf '%s' "$VERSION" | grep -q '^[0-9A-Za-z._+-]\{1,40\}$' || bad "RELEASE.json names the version '$VERSION', which is not a version."
    printf '%s' "$PROGRAM" | grep -q "$NAME_OK" || bad "RELEASE.json names the program '$PROGRAM', which is not a plain file name."
    if [ ! -f "$FOLDER/$PROGRAM" ]; then bad "the program archive $PROGRAM is not in $FOLDER."
    elif ! awk -v f="$PROGRAM" -v h="$PROGRAM_SHA" '$2 == f && $1 == h { found = 1 } END { exit !found }' "$FOLDER/SHA256SUMS" || [ "$(hash_of "$FOLDER/$PROGRAM")" != "$PROGRAM_SHA" ]; then
        bad "the program archive $PROGRAM is not the file SHA256SUMS and RELEASE.json describe."
    elif ! safe_archive "$FOLDER/$PROGRAM" "jdub-$VERSION"; then
        bad "the program archive $PROGRAM is not one JDUB made."
    fi
    if [ -n "$TOOLS_FILE" ] && { ! printf '%s' "$TOOLS_FILE" | grep -q "$NAME_OK" || [ ! -f "$FOLDER/$TOOLS_FILE" ] || ! awk -v f="$TOOLS_FILE" '$2 == f { found = 1 } END { exit !found }' "$FOLDER/SHA256SUMS"; }; then
        bad "RELEASE.json names the tools file '$TOOLS_FILE', which is not a plain file name, is not in $FOLDER, or is not listed in SHA256SUMS."
    fi
}

# safe_archive - refuse a program archive that holds anything outside its one folder, a link or a device.
#   Inputs:  $1 the archive; $2 the one folder it may hold.
#   Returns: 0 when every entry is a file or folder inside it; 1 otherwise, after saying which.
#   Calls:   tar, awk, say.
safe_archive() {
    local names kinds
    names="$(tar -tzf "$1")" || return 1
    if printf '%s\n' "$names" | awk -v top="$2" '$0 != top && index($0, top "/") != 1 { exit 1 } /(^|\/)\.\.(\/|$)/ { exit 1 } /^\// { exit 1 }'; then :; else say "  the archive holds a path outside $2"; return 1; fi
    kinds="$(tar -tvzf "$1" | cut -c1)"
    if printf '%s\n' "$kinds" | grep -qv '^[-d]$'; then say "  the archive holds a link or a device, and a program archive holds files only"; return 1; fi
}

# check_prefix - refuse a --prefix that is a whole disk or the home folder, which this program must not fill or empty.
#   Inputs:  --prefix.
#   Returns: 0; ends the run when the prefix is empty, /, or the home folder.
#   Calls:   stop.
check_prefix() { case "$PREFIX" in ""|/|"$HOME") stop "--prefix $PREFIX is not a folder this program may fill or empty; name one of its own" ;; esac; }

# install_program - put the program under the prefix, make `current` point at it, and write the jdub command.
#   Inputs:  the folder; --prefix, --bin and --config.
#   Returns: 0; stops the run when a step fails. Installing the same archive again changes nothing.
#   Calls:   check_prefix, mktemp, tar, mv, rm, ln, mkdir, chmod, printf, quote, cp, grep, stop, ok, note.
install_program() {
    local target="$PREFIX/jdub-$VERSION" stage launcher="$BIN/jdub" tmp
    check_prefix
    if [ -e "$launcher" ] && ! grep -q "$MARK" "$launcher" 2>/dev/null; then stop "$launcher exists and was not made by this program: move it away, or choose another folder with --bin"; fi
    mkdir -p "$PREFIX" "$BIN" "$CONFIG"
    if [ -f "$PREFIX/.installed-$VERSION" ] && [ "$(cut -d' ' -f1 "$PREFIX/.installed-$VERSION")" = "$PROGRAM_SHA" ] && [ -x "$target/jdub" ]; then
        ok "the program of version $VERSION is already in $target."
    else
        stage="$(mktemp -d "$PREFIX/.incoming.XXXXXX")"
        tar -xzf "$FOLDER/$PROGRAM" -C "$stage" --no-same-owner || { rm -rf "$stage"; stop "the program archive could not be unpacked."; }
        [ -x "$stage/jdub-$VERSION/jdub" ] || { rm -rf "$stage"; stop "the program archive has no runnable jdub in it."; }
        rm -rf "$target"
        mv "$stage/jdub-$VERSION" "$target"
        rmdir "$stage"
        printf '%s %s\n' "$PROGRAM_SHA" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$PREFIX/.installed-$VERSION"
        CHANGED=1
        ok "the program of version $VERSION is in $target."
    fi
    ln -sfn "jdub-$VERSION" "$PREFIX/current"
    tmp="$(mktemp "$BIN/.jdub.XXXXXX")"
    # shellcheck disable=SC2016  # the dollar signs are for the shell that runs the command, which is not this one
    printf '#!/bin/sh\n# %s\nJDUB_CONFIG_DIR=${JDUB_CONFIG_DIR:-%s}\nexport JDUB_CONFIG_DIR\nexec %s "$@"\n' "$MARK" "$(quote "$CONFIG")" "$(quote "$PREFIX/current/jdub")" > "$tmp"
    chmod 0755 "$tmp"
    mv -f "$tmp" "$launcher"
    [ -f "$CONFIG/README.md" ] || cp "$target/iac/config/README.md" "$CONFIG/README.md" 2>/dev/null || true
    ok "the command is $launcher, and it keeps your configuration in $CONFIG."
    case ":$PATH:" in *":$BIN:"*) ;; *) note "$BIN is not on your PATH: add the line  export PATH=\"$BIN:\$PATH\"  to your shell's profile, or run $launcher by its whole name." ;; esac
}

# join_file - put one file of the seed together from its parts, and check the whole against its hash.
#   Inputs:  $1 the name; $2 the hash of the whole; the parts after them, in order.
#   Returns: 0; stops the run when the whole does not match. One part is linked and not copied.
#   Calls:   ln, cat, hash_of, stop.
join_file() {
    local name="$1" want="$2" part; shift 2
    if [ $# -eq 1 ]; then ln -s "$FOLDER/$1" "$STAGE/$name"; else for part in "$@"; do cat "$FOLDER/$part"; done > "$STAGE/$name"; fi
    [ "$(hash_of "$STAGE/$name")" = "$want" ] || stop "the parts of $name do not join into the file the release describes: the copy is damaged."
}

# free_kib - how much room there is where the seed is put together.
#   Inputs:  $1 a folder.
#   Returns: 0; prints the free kibibytes of the disk that holds it.
#   Calls:   df, awk.
free_kib() { df -Pk "$1" | awk 'NR == 2 { print $4 }'; }

# load_seed - join the seed of this processor family from its parts and load it with `jdub seed load`.
#   Inputs:  the plan, the folder, --no-seed.
#   Returns: 0; stops the run when the seed cannot be loaded (the program stays installed).
#   Calls:   mkdir, mktemp, free_kib, join_file, cp, hash_of, jdub, stop, ok, note, say.
load_seed() {
    local arch="$1" kind name want bytes rest need=0 parts
    if [ -z "$SEEDJSON" ]; then
        if [ -s "$PLAN.arches" ]; then
            note "this release has no seed for $arch (it has:$(cat "$PLAN.arches")): the program is installed, and a cluster needs a seed for this computer."
        else
            note "this release carries no seed: the program is installed, and a cluster needs a seed ('jdub seed build' makes one on a computer with internet, 'jdub seed load' loads it)."
        fi
        return 0
    fi
    if "$BIN/jdub" seed status >/dev/null 2>&1; then ok "the seed is already loaded on this computer."; return 0; fi
    mkdir -p "$STATE"
    while read -r kind name want bytes rest; do
        if [ "$kind" = file ] && [[ "$name" == k3s-* ]]; then need=$((need + 2 * bytes))
        elif [ "$kind" = file ] && [ "$(printf '%s' "$rest" | wc -w)" -gt 1 ]; then need=$((need + bytes)); fi
    done < "$PLAN"
    if [ "$(free_kib "$STATE")" -lt $((need / 1024 + 262144)) ]; then stop "there is not enough room in $STATE for the seed: about $((need / 1048576 + 256)) MiB are needed while it is put together."; fi
    STAGE="$(mktemp -d "$STATE/incoming.XXXXXX")"
    while read -r kind name want bytes parts; do
        # shellcheck disable=SC2086  # the parts are plain file names with no spaces; word splitting is what separates them
        if [ "$kind" = file ]; then say "  ...   putting $name together"; join_file "$name" "$want" $parts; fi
    done < "$PLAN"
    cp "$FOLDER/$SEEDJSON" "$STAGE/SEED.json"
    [ "$(hash_of "$STAGE/SEED.json")" = "$SEEDJSON_SHA" ] || stop "SEED.json is not the file the release describes."
    "$BIN/jdub" seed load "$STAGE" || stop "the seed was not loaded: the reason is above. The program is installed; run this again when it is put right."
    CHANGED=1
    ok "the seed is loaded."
    if [ "$SCANNED" = no ]; then note "the images of the seed are pinned by digest and nothing more: not scanned, not hardened, no signature checked (the release gate that does these is milestone M8)."; fi
}

# remove_program - take the program and the command away.
#   Inputs:  --prefix and --bin.
#   Returns: 0; only the versions this program installed (each has an .installed-VERSION file) and its own command are removed; your configuration, clusters and seed are kept.
#   Calls:   check_prefix, grep, rm, rmdir, ok, note.
remove_program() {
    local marker
    check_prefix
    if [ -f "$BIN/jdub" ] && grep -q "$MARK" "$BIN/jdub"; then rm -f "$BIN/jdub"; ok "the command $BIN/jdub is gone."; else note "there is no jdub command of this program in $BIN."; fi
    if [ -d "$PREFIX" ]; then
        for marker in "$PREFIX"/.installed-*; do
            if [ -f "$marker" ]; then rm -rf "$PREFIX/jdub-${marker##*/.installed-}" "$marker"; fi
        done
        rm -rf "$PREFIX"/.incoming.*
        if [ -L "$PREFIX/current" ]; then rm -f "$PREFIX/current"; fi
        rmdir "$PREFIX" 2>/dev/null || true
        ok "the program is gone from $PREFIX."
    fi
    note "kept: your configuration ($CONFIG), and your clusters and the seed (${STATE}). Remove a cluster with 'jdub destroy --purge' before you remove the program, and the folders by hand when you want them gone."
}

# main - check, then install, then load the seed; or remove.
#   Inputs:  the words after the program name.
#   Returns: 0 done; 1 stopped.
#   Calls:   parse, check_computer, verify_folder, read_plan, machine_arch, install_program, load_seed, remove_program, quote, stop, say, ok, note.
main() {
    local arch
    parse "$@"
    trap cleanup EXIT
    if [ "$REMOVE" = 1 ]; then remove_program; return 0; fi
    arch="$(machine_arch)"
    say "JDUB setup, from $FOLDER"
    check_computer
    verify_folder
    [ "$ISSUES" = 0 ] && read_plan "$arch"
    [ "$ISSUES" = 0 ] || stop "$ISSUES thing(s) must be put right first (above)."
    if [ "$CHECK" = 1 ]; then say "Ready: version $VERSION can be set up here (seed for $arch: $([ -n "$SEEDJSON" ] && echo yes || echo no)). Nothing was changed."; return 0; fi
    install_program
    if [ "$SEED" = 1 ]; then load_seed "$arch"; else note "the seed was left alone (--no-seed): run this again without it to load it."; fi
    say ""
    say "JDUB $VERSION is installed."
    say "  next: jdub up                     a cluster of one node on this computer (the standard profile)"
    say "        jdub up --profile local-dev  three nodes, to try what high availability looks like"
    if [ -n "$TOOLS_FILE" ]; then say "        jdub tools install --from $(quote "$FOLDER")   the scanners JDUB's own pipeline runs, from this release, with no network"; fi
    say "        jdub docs                   the guides"
}

main "$@"
