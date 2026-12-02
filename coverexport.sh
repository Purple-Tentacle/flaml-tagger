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

# export the cover of the first flac-file in directory $1
export_cover() {
    local file
    file=$(find "$1" -maxdepth 1 -type f -iname '*.flac' | sort | head -n 1)
    if [ -z "$file" ]; then
        echo "no flac-file in $1"
        return 1
    fi
    echo "$file"
    metaflac --export-picture-to="$1/cover.png" "$file"
}

if [ "$batch" -eq 0 ]; then
    export_cover "$1"
    exit
fi

# batch mode: every directory below $1 that contains flac-files
exported=0
skipped=0
failed=0
while IFS= read -r -d '' dir; do
    if [ -z "$(find "$dir" -maxdepth 1 -type f -iname '*.flac' -print -quit)" ]; then
        continue
    fi
    if [ -f "$dir/cover.png" ] && [ "$force" -eq 0 ]; then
        echo "cover.png exists, skipping $dir"
        skipped=$((skipped + 1))
    elif export_cover "$dir"; then
        exported=$((exported + 1))
    else
        echo "no cover exported for $dir"
        failed=$((failed + 1))
    fi
done < <(find "$1" -mindepth 1 -type d -print0 | sort -z)

echo "exported: $exported, skipped: $skipped, failed: $failed"
[ "$failed" -eq 0 ]
