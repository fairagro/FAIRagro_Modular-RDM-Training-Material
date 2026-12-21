"""
Creates slide preview images for the teaching script pages.

1. Finds all .odp files in Bricks_LibreOffice/
2. Converts them to PDF with LibreOffice
3. Turns every PDF page into a small JPG image
4. Writes previews/index.json: which images belong to which brick ID

Usage (from the repository root):
    python website/scripts/make_previews.py        # all topics
    python website/scripts/make_previews.py 05     # only topic 05
"""

import json              # to write the list that tells us which image belongs to which brick ID
import re                # for patterns in texts (brick ID)
import shutil            # to find programs on the computer (e.g. LibreOffice)
import subprocess        # to start LibreOffice
import sys               # to read what you type after the script name (e.g. "05")
import tempfile          # to create a temporary folder that is deleted afterwards
import zipfile           # .odp files are ZIP archives; we look inside them
from pathlib import Path # for file and folder paths

import pymupdf              # turns PDF pages into images

# Folders
WEBSITE = Path(__file__).resolve().parents[1]   # .../website; means: take the current place of our script and go up one folder (website/scripts/make_previews.py -> website/), this ensures that the script always works no matter where we run it
REPO = WEBSITE.parent                           # the repository folder
BRICKS = REPO / "Bricks_LibreOffice"
OUT = WEBSITE / "previews"

# Settings
IMAGE_WIDTH = 640   # width of the preview images in pixels
JPEG_QUALITY = 80   # 0-100, higher = better quality but bigger files
BATCH_SIZE = 25     # how many files LibreOffice converts at once

# A brick ID at the start of a file name, e.g. "05-02-03" in "05-02-03_NamingConvention_Creation.odp"
BRICK_ID = re.compile(r"^(\d{2}(?:-\d{2})*[a-z]?)_")  # regex: \d{2} = 2 digits ; (?:-\d{2})* = any number of times: “hyphen followed by two digits” ; [a-z]? = allows an optional letter for variants ; _ = underscore immediately following the ID

def find_soffice(): # searches for LibreOffice
    """Find the LibreOffice program (soffice)."""
    path = shutil.which("soffice") # finds programs that are written in PATH
    if path:
        return path
    windows_path = Path(r"C:\Program Files\LibreOffice\program\soffice.exe") # otherwise searches the usual windows path
    if windows_path.exists():
        return str(windows_path)
    return None # if LibreOffice is not found, the function returns None


def is_lfs_pointer(path): # identifies placeholder files
    """True if the file is only a Git LFS placeholder, not the real presentation."""
    if path.stat().st_size > 1024: # bigger than 1 KB = a real presentation, not a placeholder; large files are stored in the repository via Git LFS
        return False
    return path.read_bytes().startswith(b"version https://git-lfs") # if the LFS files have not been downloaded, they are replaced by a tiny text file that begins with `version https://git-lfs`; these are skipped, as LibreOffice can't open them


def first_content_slide(odp, slide_count): # identifies the first content slide
    """Number of the first slide that is not a section title slide (master page "TITLE")."""
    try:
        with zipfile.ZipFile(odp) as z:
            xml = z.read("content.xml").decode("utf-8") # opens the .odp file as a ZIP archive and reads the `content.xml` file, which contains the structure of all slides
    except (zipfile.BadZipFile, KeyError):
        return 0
    pages = re.findall(r"<draw:page\s[^>]*>", xml) # `re.findall(r"<draw:page\s[^>]*>", …)` is used to locate all the slides; in the XML, each slide begins with `<draw:page …>`
    pages = [p for p in pages if 'presentation:visibility="hidden"' not in p] # hidden slides are filtered out, as they are also absent from the PDF
    if len(pages) != slide_count:
        return 0 #if the count does not match the number of images, the function returns 0 as a safeguard, signaling to start at slide 1
    for number, page in enumerate(pages): # iterates through the slides
        if 'draw:master-page-name="TITLE"' not in page: 
            return number # returns the index of the first slide that does not use the "TITLE" master slide
    return 0


def pretty_name(stem, brick_id): # attempt to turn the file names into readable titles for the preview window 
    """'05-02-03_NamingConvention_Creation' -> 'NamingConvention Creation'"""
    return stem[len(brick_id):].strip("_").replace("_", " ") # cuts off the ID at the beginning, removes underscores and replaces the remaining ones with spaces


def pdf_to_images(pdf, target_dir):
    """Save every page of the PDF as 01.jpg, 02.jpg, ... in target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True) # creates folder for the images; `parents=True` creates missing parent folder; `exist_ok=True` ensures that there is no error if the folder already exists
    for old in target_dir.glob("*.jpg"): # deletes old images in the folder; otherwise if a presentation used to have 10 slides and now has only 8 slides the old images 09 and 10 would have been left in the folder 
        old.unlink()

    images = [] # empty list that stores the paths of the created images
    with pymupdf.open(pdf) as doc: # opens PDF; with ensures that the file will be automatically closed afterwards
        for number, page in enumerate(doc, start=1): # goes through all the pages and enumerates them; starting at 1 since the files are supposed to be named 01.jpg etc.
            zoom = IMAGE_WIDTH / page.rect.width # calculates how much the page should be enlarged or reduced in size so that the image is exactly 640 pixels wide, the height automatically adjusts
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)) # "photographs" the pdf; pixmap is an image of pixels
            out = target_dir / f"{number:02d}.jpg" # builds the file name; :02d = number with at least 2 digits, 0 at the beginning (3 -> 03.jpg); ensures the images are sorted correctly
            pix.save(out, jpg_quality=JPEG_QUALITY) # saves the image as jpg with the quality of the settings
            images.append(out) # adds the path to the list
    return images # returns the list


def main(): 
    soffice = find_soffice()
    if not soffice:
        print("make_previews: LibreOffice not found - skipping slide previews.")
        return # if LibreOffice is not found, the script gives a warning and stops (return) with no error; this makes sure that the website building doesn't fail

    # 1. Collect all presentations (optionally only some topics, e.g. "05")
    topics = sys.argv[1:] # the words after the script name (e.g. `python website/scripts/make_previews.py 05` -> "05")
    files = []
    for odp in sorted(BRICKS.rglob("*.odp")): # finds all .odp-files in all sub folders of `Bricks_LibreOffice`
        topic = odp.relative_to(BRICKS).parts[0] # gets the topic folder name (e.g. "05_DataOrganisation")
        if topics and not any(topic.startswith(t) for t in topics):
            continue
        if not BRICK_ID.match(odp.name) or is_lfs_pointer(odp):
            continue # these files will be skipped, e.g. other topics, files with no brick ID, LFS-placeholders
        files.append(odp)
    print(f"make_previews: converting {len(files)} presentations ...")
    OUT.mkdir(exist_ok=True)
    index_file = OUT / "index.json"
    if index_file.exists():
        index = json.loads(index_file.read_text(encoding="utf-8"))
    else:
        index = {} # list will be loaded, if `index.json` already exists the list will be read in to make sure that other topics are not lost, even if only one topic is being created

    with tempfile.TemporaryDirectory() as tmp: # creates a folder that will be automatically deleted at the end; only used for PDF-files that will only be needed shortly
        tmp = Path(tmp)
        profile = (tmp / "lo-profile").as_uri()
        pdf_dir = tmp / "pdf"

        # 2. Convert to PDF with LibreOffice, 25 files at a time
        for start in range(0, len(files), BATCH_SIZE): # counts in steps of 25 (0, 25, 50...), 25 files will be converted at once; works quicker than 1 at a time
            batch = files[start:start + BATCH_SIZE]
            subprocess.run(
                [soffice, f"-env:UserInstallation={profile}", "--headless", # gives LibreOffice a new fresh profile; converting works even if LibreOffice is opened; `headless`= no window
                 "--convert-to", "pdf", "--outdir", str(pdf_dir), *map(str, batch)], # hands over the 25 file paths individually to LibreOffice
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, # `check=True` makes sure the script stops if LibreOffice reports an error
            )
            print(f"  {min(start + BATCH_SIZE, len(files))}/{len(files)}")

        # 3. Remove old entries of the presentations we just converted
        converted = {f.stem for f in files}
        for brick_id in list(index):
            index[brick_id] = [d for d in index[brick_id] if d["file"] not in converted]

        # 4. Turn the PDFs into images and add them to the index
        for odp in files:
            pdf = pdf_dir / (odp.stem + ".pdf")
            if not pdf.exists():
                print(f"  ! could not convert {odp.name}")
                continue
            brick_id = BRICK_ID.match(odp.name).group(1)
            images = pdf_to_images(pdf, OUT / odp.stem)
            index.setdefault(brick_id, []).append({ # if an ID still has no entry, an empty list will be created; makes sure that for one ID multiple presentations can be connected to e.g. online and in-person
                "file": odp.stem, # file name with no suffix
                "name": pretty_name(odp.stem, brick_id), # the title
                "start": first_content_slide(odp, len(images)), # first content slide
                "slides": [img.relative_to(WEBSITE).as_posix() for img in images], # paths to the images
            })

    # 5. Save the index
    index = {k: sorted(v, key=lambda d: d["file"]) for k, v in sorted(index.items()) if v}
    index_file.write_text(json.dumps(index, indent=1), encoding="utf-8")
    print(f"make_previews: done, {len(index)} brick IDs in previews/index.json")


if __name__ == "__main__":
    main() # runs main() when the script is directly started