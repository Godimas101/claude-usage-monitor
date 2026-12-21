# Textures

The wear on the Overseer case is cut out of ten photo sets from ambientCG and Poly Haven.
Every set is CC0 1.0 (public domain): no credit is needed, and changed copies may be shared.
`SOURCES.json` lists each set with its page, its licence page and the sha256 of every file used.
The photo sets are not in this repository; `design/mockups/overseer/frame/build_parts.py` takes their folder as an argument.
The finished parts are part of this project and fall under its own licence.

The parts in this folder are copies, byte for byte, of the ones the desktop surfaces need from the approved frame:
`design/mockups/overseer/frame/parts/` (the widget's head, foot, sides and losses, the strip's plates, the print's wear) and
`design/mockups/overseer/frame/desktop/parts/` (the desk plate, the hover card's rail and foot, the widget's upper sides and
hairline). `tests/test_skin_overseer.py` holds them to those files.
