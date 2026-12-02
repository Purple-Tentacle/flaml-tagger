#!/usr/bin/env python3
"""Create a tags.yaml for tag.sh from a rocky-beach.com episode page.

Usage:
    rb2yaml.py 11                          # episode number, yaml to stdout
    rb2yaml.py https://www.rocky-beach.com/hoerspiel/folgen/011.html
    rb2yaml.py 11 -o "011 Das Gespensterschloss"   # writes <dir>/tags.yaml
    rb2yaml.py saved-page.html             # parse a local copy
    rb2yaml.py "(011) Das Gespensterschloss"   # album directory (or "." inside it):
                                           # number from its name, writes tags.yaml there
    rb2yaml.py 100 --disc 2                # one CD of a multi-disc episode
    rb2yaml.py -b "Die drei Fragezeichen"  # batch: a tags.yaml for every album
                                           # directory with flac-files below it

Only the Python standard library is needed.
"""
import argparse
import html
import json
import os
import re
import sys
import time
import urllib.request

URL_TEMPLATE = "https://www.rocky-beach.com/hoerspiel/folgen/{:03d}.html"
MAIN_ROLES = ("Justus Jonas", "Peter Shaw", "Bob Andrews")


def fetch(source):
    """Return the page as text. source is a number, a URL or a local file."""
    if source.isdigit():
        source = URL_TEMPLATE.format(int(source))
    if re.match(r"https?://", source):
        req = urllib.request.Request(source, headers={"User-Agent": "rb2yaml"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
    else:
        with open(source, "rb") as fh:
            raw = fh.read()
    try:
        return raw.decode("utf-8"), source
    except UnicodeDecodeError:
        return raw.decode("iso-8859-15"), source


def text(fragment):
    """Strip tags, decode entities and collapse whitespace."""
    fragment = re.sub(r"<!--.*?-->", " ", fragment, flags=re.S)
    fragment = re.sub(r"<[^>]*>", " ", fragment)
    fragment = html.unescape(fragment).replace("\xa0", " ")
    fragment = re.sub(r"\s+", " ", fragment).strip()
    return re.sub(r"\s+([,;])", r"\1", fragment)


def sections(page):
    """Split the page at its section headers: {header: html below it}."""
    parts = re.split(r'<td[^>]*class="?balken-left"?[^>]*>(.*?)</td>', page, flags=re.S | re.I)
    return {text(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}


def find_section(secs, keyword):
    for name, body in secs.items():
        if keyword.lower() in name.lower():
            return body
    return ""


def rows(fragment):
    """Yield the cell texts of every two-column table row."""
    # split on the opening tags: some pages leave rows and cells unclosed
    for row in re.split(r"<tr[^>]*>", fragment, flags=re.I)[1:]:
        cells = [text(c) for c in re.split(r"<td[^>]*>", row, flags=re.I)[1:]]
        if len(cells) >= 2 and cells[0] and cells[1]:
            yield cells[0], cells[1]


def parse(page, source=""):
    secs = sections(page)
    warnings = []

    # album number: "# 011" in the page header, else from the file name
    m = re.search(r"#\s*(\d{1,3})\s*<", page) or re.search(r"(\d{3})\.html?$", source)
    number = "{:03d}".format(int(m.group(1))) if m else ""
    if not number:
        warnings.append("episode number not found")

    # album title: <title>Das Gespensterschloß (Hörspiel)</title>
    m = re.search(r"<title>(.*?)</title>", page, flags=re.S | re.I)
    album = re.sub(r"\s*\([^()]*H.rspiel\)\s*$", "", text(m.group(1))) if m else ""
    # specials: "... und der Tornadojäger" -> "Der Tornadojäger"
    m = re.match(r"\.\.\.\s*und\s+(.+)", album)
    if m:
        album = m.group(1)[0].upper() + m.group(1)[1:]
    if not album:
        warnings.append("album title not found")

    description = text(find_section(secs, "lle verspricht"))
    if not description:
        warnings.append("description not found")

    speakers = list(rows(find_section(secs, "Sprecher")))
    studio = {k.rstrip(":"): v for k, v in rows(find_section(secs, "Studio"))}

    m = re.search(r"\b(\d{4})\b", studio.get("Erscheinungsdatum", ""))
    date = m.group(1) if m else ""
    if not date:
        warnings.append("release date not found")

    # one <ol> per CD
    discs = []
    # split on the opening tags: some pages have no or a wrong closing tag
    for ol in re.split(r"<ol[^>]*>", find_section(secs, "Tracks"), flags=re.I)[1:]:
        ol = re.split(r"</ol>", ol, flags=re.I)[0]
        items = [text(re.split(r"</li>", t, flags=re.I)[0])
                 for t in re.split(r"<li[^>]*>", ol, flags=re.I)[1:]]
        items = [t for t in items if t]
        if items:
            discs.append(items)
    if not discs:
        discs = br_tracks(find_section(secs, "Tracks"))
    return {
        "number": number,
        "album": album,
        "description": description,
        "speakers": speakers,
        "conductor": director(studio),
        "date": date,
        "discs": discs,
    }, warnings


def br_tracks(fragment):
    """Track list of the specials: one title per line, separated by <br>,
    a line "CD 1" starts the next disc."""
    discs = []
    current = None
    fragment = re.split(r"<td[^>]*>\s*</td>|</table>", fragment, flags=re.I)[0]
    for line in re.split(r"<br\s*/?>|<p[^>]*>", fragment, flags=re.I):
        line = text(line)
        if not line:
            continue
        if re.fullmatch(r"(CD|Disc|Teil)\s*[0-9A-F]\s*:?", line, flags=re.I):
            current = None
            continue
        if current is None:
            current = []
            discs.append(current)
        current.append(line)
    return discs


def director(studio):
    """Regie, Produktion und Regie, Sprachregie ... but not Tonregie."""
    keys = list(studio)
    for wanted in (lambda k: k.strip() == "Regie",
                   lambda k: "Regie" in k,
                   lambda k: "regie" in k.lower() and "ton" not in k.lower()):
        for k in keys:
            if wanted(k):
                return studio[k]
    return ""


def select_disc(data, disc):
    """Set tracks, discnumber and disctotal: one disc, or with disc=None all tracks."""
    discs = data["discs"]
    if disc is None:
        data.update(tracks=[t for d in discs for t in d], discnumber=1, disctotal=1)
    elif 1 <= disc <= len(discs):
        data.update(tracks=discs[disc - 1], discnumber=disc, disctotal=len(discs))
    else:
        raise ValueError("disc {} wanted, but the page lists {} disc(s)".format(disc, len(discs)))


def pick_artists(speakers, all_speakers):
    if all_speakers:
        chosen = [name for _, name in speakers]
    else:
        chosen = []
        for role in MAIN_ROLES:
            chosen += [name for r, name in speakers if r.startswith(role)]
    return list(dict.fromkeys(chosen))  # unique, order kept


def plain_name(value):
    """For album and track titles: no special characters like !?"""
    value = re.sub(r"['’‘´`]", "", value)
    value = re.sub(r"[^\w .,-]|_", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def q(value):
    """Double-quoted YAML scalar (JSON string syntax is valid YAML)."""
    return json.dumps(value, ensure_ascii=False)


def to_yaml(data, artists, args):
    out = ["titles:"]
    for i, title in enumerate(data["tracks"]):
        out.append("  {}:".format(i))
        out.append("    tracknumber: {}".format(q("{:02d}".format(i + 1))))
        out.append("    title: {}".format(q(plain_name(title))))
        out.append("    artists:")
        out += ["      - {}".format(q(a)) for a in artists]
    out += [
        "album: " + q(plain_name(data["album"])),
        "albumnumber: " + q(data["number"]),
        "date: " + (data["date"] or '""'),
        "discnumber: {}".format(data["discnumber"]),
        "disctotal: {}".format(data["disctotal"]),
        "description: " + q(data["description"]),
        "albumartist: " + q(args.albumartist),
        "genre: " + q(args.genre),
        "organisation: " + q(args.organisation),
        "conductor: " + q(data["conductor"]),
    ]
    return "\n".join(out) + "\n"


NUMBER_RE = re.compile(r"\D{0,3}(\d{1,3})(?!\d)")
DISC_RE = re.compile(r"\b(?:CD|Disc|Disk|Teil)\s*[-_]?\s*(\d|[A-F])\b", re.I)


def episode_number(directory):
    """Episode number from the start of the directory name ("011 ...", "(011) ...")."""
    m = NUMBER_RE.match(os.path.basename(os.path.abspath(directory)))
    return m.group(1) if m else None


def count_flacs(directory):
    return sum(1 for f in os.listdir(directory)
               if f.lower().endswith(".flac") and os.path.isfile(os.path.join(directory, f)))


def build(source, args):
    """Fetch and parse one episode. Returns (data, warnings); disc is not yet selected."""
    page, source = fetch(source)
    data, warnings = parse(page, source)
    data["artists"] = pick_artists(data["speakers"], args.all_speakers)
    if not data["artists"]:
        warnings.append("no speakers found for artists")
    if not data["conductor"]:
        warnings.append("director (Regie) not found")
    return data, warnings


def guess_disc(data, directory, flacs):
    """Batch mode: which disc of a multi-disc episode is in this directory?
    Returns (disc or None, note)."""
    discs = data["discs"]
    if len(discs) < 2:
        return None, ""
    total = sum(len(d) for d in discs)
    # "CD 2", "Disc B" ... in the directory name
    m = DISC_RE.search(os.path.basename(directory))
    if m:
        d = m.group(1).upper()
        disc = int(d) if d.isdigit() else ord(d) - ord("A") + 1
        if 1 <= disc <= len(discs):
            return disc, ""
    if flacs == total:
        return None, ""
    # otherwise the disc with the matching number of tracks, if there is exactly one
    fits = [i + 1 for i, d in enumerate(discs) if len(d) == flacs]
    if len(fits) == 1:
        return fits[0], "disc {} chosen by the number of flac-files".format(fits[0])
    return None, "page lists {} discs, disc not recognised, all titles written".format(len(discs))


def batch(args):
    """Write a tags.yaml into every directory below args.source that has flac-files."""
    root = args.source
    if not os.path.isdir(root):
        sys.exit("error: not a directory: " + root)
    cache = {}
    counts = {"written": 0, "skipped": 0, "failed": 0}
    for directory, subdirs, _ in os.walk(root):
        subdirs.sort()
        if os.path.samefile(directory, root):
            continue
        flacs = count_flacs(directory)
        if not flacs:
            continue
        target = os.path.join(directory, "tags.yaml")
        if os.path.exists(target) and not args.force:
            print("tags.yaml exists, skipping " + directory)
            counts["skipped"] += 1
            continue
        # "100 Toteninsel/CD 2": the number can also come from the parent directory
        number = None
        if not DISC_RE.match(os.path.basename(directory)):  # "CD 1" is not episode 1
            number = episode_number(directory)
        number = number or episode_number(os.path.dirname(os.path.abspath(directory)))
        if not number:
            print("no episode number in the directory name, skipping " + directory)
            counts["failed"] += 1
            continue
        number = int(number)
        if number not in cache:
            if cache:
                time.sleep(1)  # be gentle to the server
            try:
                cache[number] = build(str(number), args)
            except OSError as err:
                cache[number] = err
        if isinstance(cache[number], OSError):
            print("cannot read episode {}: {}, skipping {}".format(number, cache[number], directory))
            counts["failed"] += 1
            continue
        data, warnings = cache[number]
        data = dict(data)
        if not data["discs"]:
            print("no tracks found on the page of episode {}, skipping {}".format(number, directory))
            counts["failed"] += 1
            continue
        disc, note = guess_disc(data, directory, flacs)
        select_disc(data, disc)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(to_yaml(data, data["artists"], args))
        counts["written"] += 1
        print("wrote " + target)
        notes = list(warnings) + ([note] if note else [])
        if len(data["tracks"]) != flacs:
            notes.append("{} flac-files, but {} titles".format(flacs, len(data["tracks"])))
        for n in notes:
            print("  warning: " + n)
    print("written: {written}, skipped: {skipped}, failed: {failed}".format(**counts))
    sys.exit(1 if counts["failed"] else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", help="episode number, page URL, local html file or album directory")
    ap.add_argument("-o", "--output", help="output file, or a directory (writes tags.yaml into it)")
    ap.add_argument("-b", "--batch", action="store_true",
                    help="source is a directory: write a tags.yaml into every "
                         "directory below it that contains flac-files")
    ap.add_argument("-f", "--force", action="store_true", help="overwrite an existing file")
    ap.add_argument("--all-speakers", action="store_true",
                    help="use every speaker as artist instead of only Justus, Peter and Bob")
    ap.add_argument("--album", help="album, instead of the title of the page")
    ap.add_argument("--albumnumber", help="album number, e.g. for specials without a number")
    ap.add_argument("--albumartist", default="Die drei Fragezeichen")
    ap.add_argument("--genre", default="Hörspiel")
    ap.add_argument("--organisation", default="EUROPA")
    ap.add_argument("--disc", type=int, metavar="N",
                    help="multi-disc episodes: only the tracks of disc N")
    args = ap.parse_args()

    if args.batch:
        if args.output or args.disc:
            ap.error("--batch cannot be combined with --output or --disc")
        batch(args)

    if os.path.isdir(args.source):
        # album directory: take the episode number from its name, write tags.yaml into it
        directory = os.path.abspath(args.source)
        number = episode_number(directory)
        if not number:
            sys.exit("error: no episode number at the start of the directory name: "
                     + os.path.basename(directory))
        args.source = number
        if not args.output:
            args.output = directory

    try:
        data, warnings = build(args.source, args)
        select_disc(data, args.disc)
    except (OSError, ValueError) as err:
        sys.exit("error: {}: {}".format(args.source, err))
    if not data["tracks"]:
        sys.exit("error: {}: no tracks found on the page, nothing written".format(args.source))
    if args.album:
        data["album"] = args.album
    if args.albumnumber:
        data["number"] = args.albumnumber
    elif not data["number"] and args.output and os.path.isdir(args.output):
        # specials have no number on the page: take it from the output directory
        number = episode_number(args.output)
        if number:
            data["number"] = "{:03d}".format(int(number))
    warnings = [w for w in warnings if data["number"] == "" or w != "episode number not found"]
    artists = data["artists"]
    if args.disc is None and len(data["discs"]) > 1:
        warnings.append("page lists {} discs, all tracks were put into one list; "
                        "use --disc N for a single disc".format(len(data["discs"])))
    for w in warnings:
        print("warning: " + w, file=sys.stderr)

    result = to_yaml(data, artists, args)
    if not args.output:
        sys.stdout.write(result)
        return
    target = args.output
    if os.path.isdir(target):
        target = os.path.join(target, "tags.yaml")
    if os.path.exists(target) and not args.force:
        sys.exit("error: {} exists, use --force to overwrite".format(target))
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(result)
    print("wrote " + target, file=sys.stderr)


if __name__ == "__main__":
    main()
