#!/bin/bash
# Export the embedded cover of the first flac-file in a directory to cover.png.
#   coverexport.sh <directory>           one directory
#   coverexport.sh -b [-f] <directory>   batch: every subdirectory with flac-files
#                                        -f overwrites existing cover.png files

batch=0
force=0
while getopts "bf" opt; do
    case "$opt" in
        b) batch=1 ;;
        f) force=1 ;;
        *) echo "usage: $0 [-b [-f]] <directory>"; exit 1 ;;
    esac
done
shift $((OPTIND - 1))

if [ -z "$1" ]; then
    echo "please provide directory path"
    exit 1
fi

if [ ! -d "$1" ]; then
    echo "not a directory: $1"
    exit 2
fi

# Export the cover of the first flac-file in directory $1.
# Returns 0 if cover.png was written, otherwise 3 (no flac-file) or 4 (export
# failed) and leaves the reason in $reason.
reason=""
export_cover() {
    local dir="$1" file tmp err
    reason=""
    file=$(find "$dir" -maxdepth 1 -type f -iname '*.flac' | sort | head -n 1)
    if [ -z "$file" ]; then
        reason="no flac-file in the directory"
        return 3
    fi
    if [ ! -r "$file" ]; then
        reason="cannot read $(basename "$file")"
        return 4
    fi
    if [ ! -w "$dir" ]; then
        reason="directory is not writable"
        return 4
    fi
    echo "$file"
    # export to a temporary file, so that a failed export never damages an existing cover.png
    tmp="$dir/.cover.png.tmp"
    if ! err=$(metaflac --export-picture-to="$tmp" "$file" 2>&1); then
        rm -f "$tmp"
        case "$err" in
            *"no PICTURE block"*) reason="no cover in $(basename "$file")" ;;
            "") reason="metaflac failed for $(basename "$file")" ;;
            # last line of the metaflac message, without the file name in front
            *) reason="$(basename "$file"): $(echo "$err" | grep -v '^$' | head -n 1 | sed 's/^.*: ERROR: //')" ;;
        esac
        return 4
    fi
    if [ ! -s "$tmp" ]; then
        rm -f "$tmp"
        reason="exported cover of $(basename "$file") is empty"
        return 4
    fi
    if ! mv -f "$tmp" "$dir/cover.png"; then
        rm -f "$tmp"
        reason="cannot write cover.png"
        return 4
    fi
    return 0
}

if [ "$batch" -eq 0 ]; then
    export_cover "$1"
    status=$?
    if [ "$status" -ne 0 ]; then
        echo "error: $1: $reason"
    fi
    exit "$status"
fi

# batch mode: every directory below $1 that contains flac-files
exported=0
skipped=0
problems=()
while IFS= read -r -d '' dir; do
    if [ ! -r "$dir" ] || [ ! -x "$dir" ]; then
        echo "error: $dir: cannot read the directory"
        problems+=("$dir: cannot read the directory")
        continue
    fi
    if [ -z "$(find "$dir" -maxdepth 1 -type f -iname '*.flac' -print -quit)" ]; then
        continue
    fi
    if [ -f "$dir/cover.png" ] && [ "$force" -eq 0 ]; then
        echo "cover.png exists, skipping $dir"
        skipped=$((skipped + 1))
    elif export_cover "$dir"; then
        exported=$((exported + 1))
    else
        echo "error: $dir: $reason"
        problems+=("$dir: $reason")
    fi
done < <(find "$1" -mindepth 1 -type d -print0 2>/dev/null | sort -z)

echo
echo "exported: $exported, skipped: $skipped, failed: ${#problems[@]}"
if [ "${#problems[@]}" -gt 0 ]; then
    echo
    echo "directories with problems:"
    for problem in "${problems[@]}"; do
        echo "  $problem"
    done
    exit 5
fi
