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

Only the Python standard library is needed.
"""
import argparse
import html
import json
import os
import re
import sys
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


def parse(page, source="", disc=None):
    secs = sections(page)
    warnings = []

    # album number: "# 011" in the page header, else from the file name
    m = re.search(r"#\s*(\d{1,3})\s*<", page) or re.search(r"(\d{3})\.html?$", source)
    number = "{:03d}".format(int(m.group(1))) if m else ""
    if not number:
        warnings.append("episode number not found")

    # album title: <title>Das Gespensterschloß (Hörspiel)</title>
    m = re.search(r"<title>(.*?)</title>", page, flags=re.S | re.I)
    album = re.sub(r"\s*\(H.rspiel\)\s*$", "", text(m.group(1))) if m else ""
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
    for ol in re.findall(r"<ol[^>]*>(.*?)</ol>", find_section(secs, "Tracks"), flags=re.S | re.I):
        items = [text(t) for t in re.split(r"<li[^>]*>", ol, flags=re.I)[1:]]
        items = [t for t in items if t]
        if items:
            discs.append(items)
    discnumber, disctotal = 1, 1
    if disc is not None:
        if not 1 <= disc <= len(discs):
            sys.exit("error: --disc {} given, but the page lists {} disc(s)".format(disc, len(discs)))
        tracks = discs[disc - 1]
        discnumber, disctotal = disc, len(discs)
    else:
        tracks = [t for d in discs for t in d]
        if len(discs) > 1:
            warnings.append("page lists {} discs, all tracks were put into one list; "
                            "use --disc N for a single disc".format(len(discs)))
    if not tracks:
        warnings.append("no tracks found")

    return {
        "number": number,
        "album": album,
        "description": description,
        "speakers": speakers,
        "conductor": next((v for k, v in studio.items() if "Regie" in k), ""),
        "discnumber": discnumber,
        "disctotal": disctotal,
        "date": date,
        "tracks": tracks,
    }, warnings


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


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("source", help="episode number, page URL, local html file or album directory")
    ap.add_argument("-o", "--output", help="output file, or a directory (writes tags.yaml into it)")
    ap.add_argument("-f", "--force", action="store_true", help="overwrite an existing file")
    ap.add_argument("--all-speakers", action="store_true",
                    help="use every speaker as artist instead of only Justus, Peter and Bob")
    ap.add_argument("--albumartist", default="Die drei Fragezeichen")
    ap.add_argument("--genre", default="Hörspiel")
    ap.add_argument("--organisation", default="EUROPA")
    ap.add_argument("--disc", type=int, metavar="N",
                    help="multi-disc episodes: only the tracks of disc N")
    args = ap.parse_args()

    if os.path.isdir(args.source):
        # album directory: take the episode number from its name, write tags.yaml into it
        directory = os.path.abspath(args.source)
        m = re.match(r"\D{0,3}(\d{1,3})(?!\d)", os.path.basename(directory))
        if not m:
            sys.exit("error: no episode number at the start of the directory name: "
                     + os.path.basename(directory))
        args.source = m.group(1)
        if not args.output:
            args.output = directory

    try:
        page, source = fetch(args.source)
    except OSError as err:
        sys.exit("error: cannot read {}: {}".format(args.source, err))
    data, warnings = parse(page, source, args.disc)
    artists = pick_artists(data["speakers"], args.all_speakers)
    if not artists:
        warnings.append("no speakers found for artists")
    if not data["conductor"]:
        warnings.append("director (Regie) not found")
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
