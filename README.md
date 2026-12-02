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

### Batch mode

With `-b` the script goes into every subdirectory (at any depth) that contains flac-files and tags the files there.
Directories without a tags.yaml are skipped. If a directory fails, e.g. because of a missing cover.png, the script continues with the next one.

```
./tag.sh -b "Die drei Fragezeichen"
```

To tag a whole collection:

```
./coverexport.sh -b "Die drei Fragezeichen"
./rb2yaml.py -b "Die drei Fragezeichen"
./tag.sh -b "Die drei Fragezeichen"
```

> [!NOTE]
> Check the tags.yaml files before running tag.sh, the script removes all existing tags and renames the files.

### Renaming of the directory

After tagging, the directory is renamed to the albumnumber and album of the tags.yaml, e.g. `011 Das Gespensterschloß`.
The directory is not renamed if
- a directory with this name already exists
- the disctotal is greater than 1, as all discs of the album would get the same name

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

### Errors and exit-codes
- please provide directory path
  - exit-code: 1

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
- `--albumartist`, `--genre`, `--organisation`: change the fixed values

### Errors

- an existing tags.yaml is not overwritten without `--force`
- if something is not found on the page, a warning is printed and the value stays empty
- in batch mode, directories without an episode number in the name and episodes that cannot be loaded are skipped; the exit-code is 1 if this happened
