# Size to Cut

Make Christmas and everyday cards from flat cardstock and a contrasting insert. Choose from 121 designs, each with a Simple and a Complex version,
edit the colors and greeting, then drag the slider to see a single fold or a two-stage tri-fold.
The app runs locally on macOS, Windows and Linux.

## Requirements

macOS, Windows or Linux, with internet access on first launch. The Windows and Linux launchers
have only been checked statically, not run on those systems.

### Build tools

- Python 3.12.2 with PySide6 6.12.0, installed by the launcher from `uv.lock`
- uv 0.13.4, installed by the launcher if missing
- Git, to clone with the commonUtils submodule
- [Build Deployment Manager](https://github.com/ispaure/build-deployment-manager), for tests and release ZIPs (version not pinned in the repo)

See the [development notes](https://github.com/ispaure/size-to-cut/blob/main/docs/development.md).

## Get started

Download [release.zip](https://github.com/ispaure/size-to-cut/releases/latest/download/release.zip)
and extract the entire **SizeToCut** folder somewhere writable. Use the named asset because GitHub's
automatic source archives omit commonUtils. The first launch needs internet access for Python and Qt.

| System | Launcher |
| --- | --- |
| macOS | `./LaunchSizeToCut_MAC.command` (or double-click it in Finder) |
| Windows | `LaunchSizeToCut_WIN.bat` (or double-click it in Explorer) |
| Linux | `bash LaunchSizeToCut_LINUX_UV.sh` |

Each one reads `launch_config.ini` and hands it to commonUtils' shared launcher, which
installs uv if needed, then Python 3.12.2 and the locked dependencies into `.venv`, and runs
`src/launch.py`. Arguments are passed on: `--smoke` builds the main window offscreen and
exits 0, a quick check that the app starts.

The app keeps its own files in a per-user folder: `~/Library/Application Support/SizeToCut`
on macOS, `%APPDATA%\SizeToCut` on Windows and `${XDG_CONFIG_HOME:-~/.config}/size-to-cut` on
Linux. Personal launcher overrides go in `configuration/launch_config.ini` inside it.

## Make your first card

1. Choose **Simple → Evergreen** for a single tree opening, or search for **Forest Crown** for
   a more intricate design. Drag the divider next to the gallery to see more columns.
   The app remembers the width. Double-click the divider to return to two columns.
   Start with **R20**, **Single fold** and **Corner slots**.
   In **Customize → Design version**, switch between **Simple** (the original) and **Complex**
   above **Design size**. This changes the gallery, preview and cuts for both decorated panels.
   The difficulty filter refers to the original. Complex thumbnails show the motif opening count.
   Your preset remembers the version. Older presets open as Simple.
2. Choose the insert paper and color. The defaults use Recollections White Dove for the
   blank and Essentials for the insert. The star saves favorite colors separately for each
   pack. Use **+** to match your own paper. **Keep colors** preserves your choices as you
   browse designs. Drag **Open** to check the inside.
3. Select **Cut layout** for the sheets. Each preview shows one SVG. The number next to its
   name tells you how many times to cut that sheet. The blue dashed crease is just a guide
   when you choose **Crease by hand**. **Save preset** stores your settings in
   `presets.json` in your per-user folder. Open them again from **Presets**.
4. Choose **Export files** and open **Start here.html** in the new folder for illustrated
   instructions. **Instructions.txt** has the same steps. **materials.csv** lists the
   paper references, layout dimensions, piece counts and sheets to cut.
5. Upload **cut-only.svg** to Cricut Design Space. Check its overall dimensions, including
   any rotation, against the guide. The perimeter, windows and slots share one **Basic Cut**
   path. Dark lines mark blade cuts on your white sheet. Choose **Make** and check for
   four diagonal slots around each decorated panel on the card mat. If an older file
   shows the slots on a separate mat, re-export it or
   [attach the card layers](https://help.cricut.com/hc/en-us/articles/360009380514-How-to-use-Attach-in-Design-Space)
   on Canvas. Try fine details on scrap first.
6. On a fresh canvas, upload **insert.svg** and cut the colored rectangles on the specified
   paper. Keep the larger intact white blank and the solid rectangles. Discard the shapes
   that came out of the white front. Follow the guide for extra files in larger batches.
7. With the front design on the right, crease the blank at the measurements in the guide.
   Turn it over. Tuck the corners of an insert into the diagonal slots with the color
   facing through the design. Leave each rectangle intact. Its four tips show through the
   front and the white paper covers them on the inside. Write on the blank panel and fold the cover over it.
   The defaults require no pen, scoring tool, printer or adhesive.

### Sea Turtle

Search **Sea Turtle** under **Papercuts**. The three flowers and scrolls have
52 openings in Simple. Complex adds a double shell rim, open petals and lattice
flippers for 144 openings. Keep the design at full size on R20 or larger and
try it on scrap first. The white paper stays connected around the silhouette.
A dark insert makes the floral detail easier to see.

### Easy to weed

Choose **Easy to weed** in the collection menu to see 14 designs with broad cutouts.
Search for **hearts**, **music**, **western**, **Thai pop**, **rabbit**, **turtle** or **animals**.
The number under each thumbnail counts the pieces to lift from the mat. The Simple
versions have 3–7 openings each and the Complex versions have 7–15.

For a turtle with fewer pieces, choose **Hatchling**. Simple has seven openings.
Complex adds curling leaves and flipper details for a total of fourteen.

For the least cleanup, start with **Swing Notes**, **Desert Sun** or **Cat Nap** in
Simple, leave **Front stencil** empty and choose **No border**. Shrinking the design
or adding lettering can make the pieces smaller. Try scrap cardstock first.

### Christian Christmas collection

Choose **Christian** in the collection menu or search for **Christian** to see all ten
designs. Nativity, Mary & Jesus, Three Kings and Herald Angel feature the Christmas
story. Holy Cross, Lamb of God, Open Gospel, Eucharist, Ichthys and Sacred Heart use
Christian symbols. Switch between **Simple** and **Complex** above **Design size**.
Save each version with your own greeting and paper choices to combine them in **2 on Letter**.

### Two R20 cards on one white sheet

1. Select **2 on Letter** in the main editor. Both halves start with your current design.
   Click **Top** or **Bottom**, or click a half in **Sheet**. Pick a gallery design or
   load an individual card preset. Each front can have its own version,
   size of artwork, border, greeting, font, backing, insert paper and color.
2. Use **3D card** to open the selected card. The swap button exchanges the halves.
   **Save card** beside **Reset** saves just the selected card. Both cards use a white
   R20 single fold and share the sheet count and crease method.
3. Choose **Primary Foil** and click **Use for both** to match the inserts.
   Under **Shared sheet**, **Insert packing** defaults to **4 per Letter sheet**.
   One white sheet makes two cards, leaving two spare inserts of the same color.
   Two different foil colors need a sheet each and make eight inserts. Choose
   **Exact quantity** to skip spares. Each 6 × 6 Essentials sheet makes one insert.
4. Click **Save sheet** (⌘S on Mac, Ctrl+S elsewhere) and name the pair. From either
   mode, open **Presets** or **Load preset** and choose the name under **2 on Letter**.
   This restores both designs in order, the sheet count, crease and packing choices,
   the active tab and preview. Sheet presets live in `sheet-presets.json` in your
   per-user folder. Editing saved cards separately leaves the pair unchanged.
5. Check **Sheet** and **Inserts**, then click **Export 2 cards** for one white sheet.
   Follow the illustrated guide. Upload **two-cards.svg** at 8½ × 11 in on a regular
   12 × 12 in mat. Match the paper's top left corner to the layout on the mat grid.
   Keep the exact size.
6. The existing paper edges form the outside. A single horizontal cut at 5½ in separates
   the two cards. Fold each at 4¼ in. The hand-fold file includes a 1 mm fold mark at
   the top and bottom of the sheet. With machine scoring, change the vertical blue line
   to **Score** and **Attach** it to the card. Test alignment on scrap first.

### Paper and finished sizes

Except for the full-sheet layout above, the app leaves ¼ inch clear on each edge and
can rotate the layout. It blocks an oversized
blank and keeps the selected finished card size when fitting a shorter backing. These are flat sheets for use on a regular mat.

| Recollections paper | Pack reference | Sheet | Layout |
| --- | --- | --- | --- |
| White Dove | 9515852562 | 8½ × 11 in | All single folds. Only R10 fits as a tri-fold. |
| Essentials solid core | 9515812596 | 6 × 6 in | One insert per sheet. R30, R40 and 5 × 7 use a shorter, centered insert. |
| Primary Foil | 9515852593 | 8½ × 11 in | Pairs by default in the single-card editor. **Fill sheet** cuts four R10 or R20 inserts in a 2 × 2 grid. |

The insert is cut to size. On R10, R20 and S40 it fits with the same 5 mm edge margin
whether you choose Essentials or Primary Foil. On taller cards the 6 × 6 sheet limits
the insert height to 139.7 mm (5½ in). The slots, border, design and greeting move together
to keep every opening over the colored paper. For a 5 × 7 card, cut one 117 × 139.7 mm
Essentials rectangle. Its top and bottom edges sit 19.05 mm inside the white card.
Keep all four corners intact and tuck them through the diagonal slits.

References are the numbers on the packs. Primary Foil includes red, orange, yellow, green
and blue. The preview simulates reflections as you open the card. Move **Foil light** to
see the highlights travel across a closed card. Adjust **Foil texture** for a smoother or
more pebbled finish. Select **Back · matte white** for sheets
with a white reverse. Lighting and reverse settings only affect the preview. Screen colors
and shine are estimates. **Other** uses the selected card sheet
size and includes Cricut sampler swatches. A tri-fold takes two inserts, one for the cover
and one slightly narrower for the short panel. Fold the short panel inward first.

### Stencil greetings and the paper test

- Select **Test cut** at the start of the gallery to export a 95 × 56 mm coupon. Try
  it on a scrap of the white card stock. Compare the paper bridges, small holes, star
  tips and letters after lifting the paper from the mat. The instructions list the
  dimensions. These are trials, not guaranteed minimum cut sizes.
- Type an optional **Front stencil** greeting. The app cuts capitals directly through
  the front so the insert shows through. Small paper bridges hold enclosed letter centers
  in place. Leave the greeting on **Basic Cut**. Clear the field to omit lettering.
- Short greetings may wrap to two lines. The editor blocks unsupported characters and
  layouts that would need capitals under 6.5 mm. Try shorter text or a larger card.
- The inside stays blank for handwriting. No printer, pen layer or message PDF is involved.
  Previous presets keep their design settings. Old pen greetings are left off to prevent
  accidental cuts. Enter the wording again to stencil it. The original settings are
  retained locally under `previous_cards` on the first save after migration.
- Selecting the scoring tool replaces **cut-only.svg** with **card.svg**. Change the
  blue folds to **Score** and **Attach** them to the card, or remove those lines and
  crease by hand. Never cut a fold.

## Updates

Save your work, then use **••• → Check for updates**. The app checks public stable GitHub releases
on request. Confirm to install and restart. ZIP installations verify the download checksum and
file manifest and refuse to replace edited files. Keep the hidden `.app-install.json` in place.
A clean Git checkout can switch to the tagged commit in detached HEAD mode. Use Git directly
if you want to stay on a development branch. Presets live outside the installation.

## Develop and test

Clone with `git clone --recurse-submodules https://github.com/ispaure/size-to-cut.git`.
For development, install [Build Deployment Manager](https://github.com/ispaure/build-deployment-manager)
beside the checkout. See [development and release instructions](https://github.com/ispaure/size-to-cut/blob/main/docs/development.md).
The ZIP contains only the files needed to run the app.


Tests run through the Build Manager's **Test** operation, from its app or its CLI:

```sh
build-manager start --project io.github.ispaure.sizetocut --preset Test
```

**Run Smoke** runs `src/launch.py --smoke` with the project's `.venv`. Run a launcher once
first: it creates `.venv`, which both operations use.

## Layout

| Folder | Contents |
| --- | --- |
| `src/` | The app: its package `size_to_cut/` and `launch.py`, the script the launchers run. |
| `templates/cards/` | Card designs with color suggestions, difficulty and cut shapes. |
| `manager/` | What Build Manager steps and the test runner call; `manager_helpers.py` finds the Manager's build helpers. |
| `tests/` | The tests and their runner, `run_tests.py`, which the Manager's Test operation calls. |
| `docs/` | [The development notes](https://github.com/ispaure/size-to-cut/blob/main/docs/development.md). |
| `vendor/` | commonUtils (`vendor/commonUtils/`, a pinned submodule): the shared launchers, and the library the app imports as `commonUtils`. |
| `local/` | Ignored, this machine's own inputs. Nothing goes there yet. |
| `tmp/` | Ignored, safe to delete: Manager runs, evidence, caches and scratch. |

At the root: the launchers (`LaunchSizeToCut_*`, `launch_config.ini`), the uv project
(`pyproject.toml`, `uv.lock`, `.python-version`), and `build-project.json` and
`build-tests.json`, which the Build Manager reads.
