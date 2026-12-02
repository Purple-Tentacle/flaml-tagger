# What

The main script is tag.sh, it tags flac-files based on a yaml file named tags.yaml.
A second script, coverexport.sh extracts the cover from the first flac-file in the provided directory and writes it to cover.png
A third script, rb2yaml.py creates the tags.yaml from an episode page of [rocky-beach.com](https://www.rocky-beach.com/hoerspiel/hoerueber.html).

#  Why

I have a huge collection of Die drei Fragezeichen CDs digitzed as flac-files. And I always had differences between tags and file names, wrong tags, missing tags and so on.
This is why I came up with the idea of having a file inside the folder of each album containing all information I want to tag.

# Prerequisites
- [yq](https://github.com/mikefarah/yq?tab=readme-ov-file) to parse the yaml file
  - it must be mikefarah's yq, the python yq (e.g. from `apt install yq`) does not work
- [metaflac](https://xiph.org/flac/documentation_tools_metaflac.html) to tag the flac-files
- The files must be in the right alphabetical order
- python3 for rb2yaml.py, no additional modules are needed

# Usage

## tags.sh

1. Put the tags.yaml file in the directory where the flac-files are
2. Enter the tag information to the tags.yaml file, or create the file using rb2yaml.py
3. Put a cover.png into the directory, or export it using coverexport.sh
4. Run the tags.sh, providing the directory with the flac-files

### Examples

```
./tag.sh 004\ Die\ schwarze\ Katze
./tag.sh "004 Die schwarze Katze"
./tag.sh '004 Die schwarze Katze'
```

### Without gains/peaks

By default the script scans the files and writes the gains/peaks (ReplayGain) to them, which takes most of the time.
With `-n` this is skipped. As all existing tags are removed, the files have no gains/peaks afterwards.

```
./tag.sh -n "004 Die schwarze Katze"
./tag.sh -b -n "Die drei Fragezeichen"
```

### Batch mode

With `-b` the script goes into every subdirectory (at any depth) that contains flac-files and tags the files there.
Directories without a tags.yaml are skipped. If a directory fails, e.g. because of a missing cover.png, the script continues with the next one.

```
./tag.sh -b "Die drei Fragezeichen"
```

See [Tagging a whole collection](#tagging-a-whole-collection) for the complete procedure.

> [!NOTE]
> Check the tags.yaml files before running tag.sh, the script removes all existing tags and renames the files.

### Renaming of the directory

After tagging, the directory is renamed to the albumnumber and album of the tags.yaml, e.g. `011 Das Gespensterschloß`.
The directory is not renamed if a directory with this name already exists.

For episodes with more than one CD, give each CD its own album in the tags.yaml, e.g. `Feuermond CD1`, `Feuermond CD2`. With the same album for all CDs only the first directory is renamed, as the others would get the same name.

### Errors and exit-codes
- please provide directory path of files to be tagged
  - exit-code: 1
- file tags.yaml does not exist in directory [directory]
  - exit-code: 2
- file cover.png does not exist in directory [directory]
  - exit-code: 3
- more flac-files than definitions in yaml: 9
  - exit-code: 4
- less flac-files than definitions in yaml: 7
  - exit-code: 5
- wrong or missing yq: mikefarah's yq is needed
  - exit-code: 7
- batch mode: at least one directory failed
  - exit-code: 8

## coverexport.sh

Run the coverexport.sh, providing the directory with the flac-files
> [!NOTE]
> The script tries to export the cover from the first flac-file in the directory

### Examples

```
./coverexport.sh 004\ Die\ schwarze\ Katze
./coverexport.sh "004 Die schwarze Katze"
./coverexport.sh '004 Die schwarze Katze'
```

### Batch mode

With `-b` the script goes into every subdirectory (at any depth) that contains flac-files and exports the cover there.
Directories that already have a cover.png are skipped, unless `-f` is given.

```
./coverexport.sh -b "Die drei Fragezeichen"
./coverexport.sh -b -f "Die drei Fragezeichen"
```

At the end the script prints the result and a list of all directories where something went wrong, together with the reason:

```
exported: 195, skipped: 2, failed: 3

directories with problems:
  Die drei Fragezeichen/057 Tatort Zirkus: no cover in 01 Absturz.flac
  Die drei Fragezeichen/061 Diamantenschmuggel: 01 Die Entführung.flac: reading metadata, status = "FLAC__METADATA_CHAIN_STATUS_NOT_A_FLAC_FILE"
  Die drei Fragezeichen/099 Rufmord: directory is not writable
```

An existing cover.png is only replaced if the export was successful.

### Errors and exit-codes
- please provide directory path
  - exit-code: 1
- not a directory: [directory]
  - exit-code: 2
- no flac-file in the directory
  - exit-code: 3
- the cover could not be exported, the reason is shown:
  - no cover in [file]
  - cannot read [file]
  - directory is not writable
  - cannot read the directory (batch mode)
  - [file]: [message of metaflac], e.g. if the file is damaged
  - exit-code: 4
- batch mode: at least one directory failed, see the list of directories with problems
  - exit-code: 5

## rb2yaml.py

Creates the tags.yaml for an episode of Die drei Fragezeichen from its page on rocky-beach.com, e.g. https://www.rocky-beach.com/hoerspiel/folgen/011.html

Run rb2yaml.py, providing one of
- the directory with the flac-files: the episode number is taken from the beginning of the directory name (`011 ...` or `(011) ...`) and the tags.yaml is written to this directory
- an episode number or the URL of the episode page: the yaml is printed, or written to the file or directory given with `-o`
- a saved html file of the episode page

### Examples

```
./rb2yaml.py "(011) Das Gespensterschloss"
./rb2yaml.py .
./rb2yaml.py 11
./rb2yaml.py 11 -o "011 Das Gespensterschloss"
./rb2yaml.py https://www.rocky-beach.com/hoerspiel/folgen/011.html
./rb2yaml.py 100 --disc 2 -o "100 Toteninsel CD 2"
```

### Batch mode

With `-b` the script goes into every subdirectory (at any depth) that contains flac-files and writes the tags.yaml there.
The episode number is taken from the beginning of the name of each directory.
Directories that already have a tags.yaml are skipped, unless `-f` is given.

```
./rb2yaml.py -b "Die drei Fragezeichen"
./rb2yaml.py -b -f "Die drei Fragezeichen"
```

For episodes with more than one CD the script tries to find out which CD is in the directory:
- by `CD 2`, `CD B`, `Disc 2` or `Teil 2` in the name of the directory, e.g. `100 Toteninsel CD 2` or `100 Toteninsel/CD 2`
- otherwise by the number of flac-files, if exactly one CD has this number of titles
- if all CDs are in one directory, or the CD is not recognised, all titles are written to one list

A warning is printed if the number of flac-files and titles differ, as tag.sh will refuse to tag this directory.

### Specials

Specials have no number and their own pages, e.g. the planetarium specials at `https://www.rocky-beach.com/hoerspiel/folgen/pl01.html` to `pl07.html`. Provide the URL of the page and the directory:

```
./rb2yaml.py https://www.rocky-beach.com/hoerspiel/folgen/pl02.html -o "(999) Planetarium Special - Der Tornadojaeger"
./rb2yaml.py https://www.rocky-beach.com/hoerspiel/folgen/pl03.html --disc 2 --album "Das kalte Auge CD2" -o "(999) Planetarium Special - Das kalte Auge - CD2"
```

As there is no number on the page, the albumnumber is taken from the beginning of the name of the directory given with `-o`, or from `--albumnumber`.
The batch mode does not work for specials, as the page cannot be found by the number.

### What ends up in the yaml

| yaml | source |
| --- | --- |
| titles | the track list of the page |
| artists | the speakers of Justus Jonas, Peter Shaw and Bob Andrews, for every title |
| album | the title of the episode |
| albumnumber | the number of the episode |
| date | the year of the release date |
| description | the cover text ("Was die Hülle verspricht ...") |
| conductor | the director ("Regie") |
| albumartist, genre, organisation | fixed: Die drei Fragezeichen, Hörspiel, EUROPA |

> [!NOTE]
> Special characters like ! or ? are removed from the album and the titles, as they are used for the names of the files and the directory.
> Check the tags.yaml before running tag.sh.

### Options

- `-o`, `--output`: file to write, or a directory to write the tags.yaml to
- `-b`, `--batch`: batch mode, see above
- `-f`, `--force`: overwrite an existing file
- `--disc N`: for episodes with more than one CD, use only the titles of CD N and set discnumber and disctotal. Without it all titles are written to one list.
- `--all-speakers`: use all speakers of the episode as artists
- `--album`: use this album instead of the title of the page
- `--albumnumber`: use this albumnumber instead of the number of the page
- `--albumartist`, `--genre`, `--organisation`: change the fixed values

### Errors

- an existing tags.yaml is not overwritten without `--force`
- if something is not found on the page, a warning is printed and the value stays empty
- if no titles are found on the page, no tags.yaml is written
- in batch mode, directories without an episode number in the name and episodes that cannot be loaded are skipped; the exit-code is 1 if this happened

# Tagging a whole collection

All three scripts have a batch mode (`-b`), so a complete collection of Die drei Fragezeichen can be tagged in three steps: export the covers, create the tags.yaml files, tag the files.
In the examples the collection is in the directory `Die drei Fragezeichen`.

## 1. Prepare the collection

- One directory per episode, containing the flac-files of this episode.
- The name of each directory must begin with the number of the episode, e.g. `011 Das Gespensterschloss` or `(011) Das Gespensterschloss`. The rest of the name does not matter.
- The flac-files must be in the right alphabetical order, as the titles are assigned in this order.
- Episodes with more than one CD: one directory per CD, with `CD 1`, `CD 2`, ... in the name, e.g. `100 Toteninsel CD 2` or `100 Toteninsel/CD 2`. All CDs in one directory work as well, then the titles are numbered consecutively.

```
Die drei Fragezeichen
├── (011) Das Gespensterschloss
│   ├── 01 - Man spricht vom Gespensterschloss.flac
│   ├── 02 - Echo aus dem Jenseits.flac
│   └── ...
├── (012) Der seltsame Wecker
└── 100 Toteninsel
    ├── CD 1
    ├── CD 2
    └── CD 3
```

> [!WARNING]
> tag.sh removes all existing tags, renames the files and renames the directories. This cannot be undone, so make a backup of the collection first.

## 2. Export the covers

```
./coverexport.sh -b "Die drei Fragezeichen"
```

This writes a cover.png to every directory, taken from the first flac-file.
Directories that already have a cover.png are skipped.

The last line shows the result, e.g. `exported: 198, skipped: 2, failed: 3`.
If something went wrong, a list of `directories with problems` follows, with the reason for each directory. Most of the time this is `no cover in ...`, as the flac-file has no cover: put a cover.png into these directories by hand.

## 3. Create the tags.yaml files

```
./rb2yaml.py -b "Die drei Fragezeichen"
```

This loads the page of each episode from rocky-beach.com and writes a tags.yaml to every directory.
The script waits a second between two episodes, so this takes a few minutes for a big collection.
Directories that already have a tags.yaml are skipped.

Check the output for warnings, these directories need attention:

| message | what to do |
| --- | --- |
| `8 flac-files, but 9 titles` | The files do not match the track list of the page, tag.sh will refuse this directory. Remove or add titles in the tags.yaml, or fix the files. |
| `page lists 3 discs, disc not recognised, all titles written` | Add `CD 1`, `CD 2`, ... to the name of the directory and run the script again for this directory with `-f`, or use `./rb2yaml.py <directory> --disc N -f`. |
| `disc 2 chosen by the number of flac-files` | The CD was guessed, check that it is the right one. |
| `no episode number in the directory name, skipping ...` | Rename the directory, or create the tags.yaml by hand. |
| `cannot read episode ...` | There is no page for this number, or the server did not answer. Run the script again later, or create the tags.yaml by hand. |

## 4. Check the tags.yaml files

The tags.yaml files can be edited before tagging, this is the moment to fix what you do not like:

- The album is used for the name of the directory, the titles for the names of the files. They are written as on the page, e.g. `Das Gespensterschloß` with ß.
- Special characters like ! or ? are already removed from album and titles.
- Specials and other episodes that are not on rocky-beach.com need a tags.yaml written by hand, see the tags.yaml in this repository.

To list the album of all files:

```
grep -H "^album:" "Die drei Fragezeichen"/*/tags.yaml
```

## 5. Tag the files

```
./tag.sh -b "Die drei Fragezeichen"
```

For every directory with a tags.yaml this removes the old tags, writes the gains/peaks, sets the new tags and the cover, renames the files to `<tracknumber> <title>.flac` and renames the directory to `<albumnumber> <album>`.
Calculating the gains/peaks takes some time. Use `./tag.sh -b -n` to skip this, the files then have no gains/peaks.

The last line shows the result, e.g. `tagged: 195, skipped: 3, failed: 5`.
- skipped: directories without a tags.yaml
- failed: listed with `failed: ...`, the line above shows the reason, see the errors of tag.sh

A directory is not renamed if a directory with the new name already exists. This happens for episodes with more than one CD, if all CDs have the same album in the tags.yaml.

## 6. Fix the rest

Fix the failed directories (missing cover.png, wrong number of titles) and tag them one by one:

```
./tag.sh "Die drei Fragezeichen/057 Tatort Zirkus"
```

Running `./tag.sh -b` again works as well, but it tags all directories again, including the ones that are already done.
