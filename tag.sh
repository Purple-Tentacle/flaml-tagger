#!/bin/bash
# Tag the flac-files of a directory based on its tags.yaml.
#   tag.sh [-n] <directory>      one directory
#   tag.sh -b [-n] <directory>   batch: every subdirectory with flac-files
#   -n: do not scan for gains/peaks and do not write them to the files

batch=0
gain=1
while getopts "bn" opt; do
    case "$opt" in
        b) batch=1 ;;
        n) gain=0 ;;
        *) echo "usage: $0 [-b] [-n] <directory>"; exit 1 ;;
    esac
done
shift $((OPTIND - 1))

if [ -z "$1" ]; then
    echo "please provide directory path of files to be tagged"
    exit 1
fi

# this script needs mikefarah's yq (https://github.com/mikefarah/yq);
# the python yq (jq wrapper, e.g. "apt install yq") has a different syntax
if ! yq --version 2>/dev/null | grep -q mikefarah; then
    echo "wrong or missing yq: mikefarah's yq is needed, see https://github.com/mikefarah/yq"
    exit 7
fi

# a trailing / on the directory argument is fine, drop it
if [ "$1" != "/" ]; then
    set -- "${1%/}"
fi

# batch mode: run this script for every directory below $1 that contains flac-files
if [ "$batch" -eq 1 ]; then
    tagged=0
    skipped=0
    failed=0
    # deepest directories first, as tagging renames the directory
    while IFS= read -r -d '' entry; do
        dir="${entry#*/}"
        if [ -z "$(find "$dir" -maxdepth 1 -type f -name '*.flac' -print -quit)" ]; then
            continue
        fi
        if [ ! -f "$dir/tags.yaml" ]; then
            echo "no tags.yaml, skipping $dir"
            skipped=$((skipped + 1))
            continue
        fi
        echo "=== $dir"
        options=()
        if [ "$gain" -eq 0 ]; then
            options+=(-n)
        fi
        if "$BASH" "$0" "${options[@]}" "$dir"; then
            tagged=$((tagged + 1))
        else
            echo "failed: $dir"
            failed=$((failed + 1))
        fi
    done < <(find "$1" -mindepth 1 -type d -printf '%d/%p\0' | sort -z -t/ -k1,1nr -k2)
    echo "tagged: $tagged, skipped: $skipped, failed: $failed"
    if [ "$failed" -gt 0 ]; then
        exit 8
    fi
    exit 0
fi

# check if tags.yaml file exists
if [ ! -f "$1"/tags.yaml ]; then
    echo "file tags.yaml does not exist in directory" "$1"
    exit 2
fi

# check if cover.png file exists
if [ ! -f "$1"/cover.png ]; then
    echo "file cover.png does not exist in directory" "$1"
    exit 3
fi

# check if number of flac-files and titles in yaml match
tracktotal=$(yq '.titles | length' "$1"/tags.yaml)
num_files=$(ls -1q "${1}"/*.flac | wc -l)
if ((num_files > tracktotal)); then
    echo "more flac-files than definitions in yaml:" "$num_files"
    exit 4
elif ((num_files < tracktotal)); then
    echo "less flac-files than definitions in yaml:" "$num_files"
    exit 5
fi

album="$(yq '.albumnumber' "$1"/tags.yaml) $(yq '.album' "$1"/tags.yaml)"
albumartist=$(yq '.albumartist' "$1"/tags.yaml)
echo "$albumartist" "-" "$album"
echo "tagging and renaming" "$num_files" "files in" "$1"
date=$(yq '.date' "$1"/tags.yaml)
genre=$(yq '.genre' "$1"/tags.yaml)
description=$(yq '.description' "$1"/tags.yaml)
organisation=$(yq '.organisation' "$1"/tags.yaml)
conductor=$(yq '.conductor' "$1"/tags.yaml)
discnumber=$(yq '.discnumber' "$1"/tags.yaml)
disctotal=$(yq '.disctotal' "$1"/tags.yaml)

echo "removing all tags in directory" "$1"
metaflac --remove-all "$1"/*.flac # revove all tags
if [ "$gain" -eq 1 ]; then
    echo "scanning and writing gains/peaks, this will take some time"
    metaflac --add-replay-gain "$1"/*.flac #scan for and write gains/peaks
else
    echo "skipping gains/peaks"
fi

i=0 # initialize index
echo "setting tags"
for file in "$1"/*.flac; do
    # set tags
    readarray -t artists < <(yq e ".titles.${i}.artists[]" "$1"/tags.yaml)
    for artist in "${artists[@]}"; do
        metaflac --set-tag=artist="$artist" "$file"
    done
    metaflac --set-tag=album="$album" "$file"
    metaflac --set-tag=albumartist="$albumartist" "$file"
    metaflac --set-tag=date="$date" "$file"
    metaflac --set-tag=genre="$genre" "$file"
    metaflac --set-tag=description="$description" "$file"
    metaflac --set-tag=organisation="$organisation" "$file"
    metaflac --set-tag=conductor="$conductor" "$file"
    metaflac --set-tag=tracktotal="$tracktotal" "$file"
    metaflac --set-tag=discnumber="$discnumber" "$file"
    metaflac --set-tag=disctotal="$disctotal" "$file"
    tracknumber=$(yq e .titles.[$i].tracknumber "$1"/tags.yaml)
    metaflac --set-tag=tracknumber="$tracknumber" "$file"
    title="${tracknumber} $(yq e .titles.[$i].title "$1"/tags.yaml)"
    echo "title:" $title
    metaflac --set-tag=title="$title" "$file"
    echo "importing cover picture"
    metaflac --import-picture-from="$1/cover.png" "$file" # set cover image
    echo "renaming file"
    mv "$file" "$1"/"$title".flac &> /dev/null # rename file
    i=$((i+1)) # increment index
done

#mv "$1" "$album" &> /dev/null #rename directory
# compare current directory name with intended name
# the renamed directory stays next to the old one
target="$(dirname "$1")/$album"
if [ "$(basename "$1")" == "$album" ]; then
    echo "directory name is ok, no rename needed"
elif [ -e "$target" ]; then
    echo "not renaming directory, $target already exists"
else
    echo "renaming directory to" "$target"
    mv "$1" "$target" #rename directory
fi

echo "done."
