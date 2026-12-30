# NEXARA language specification — Draft 0.1.0

## Identity
Name: NEXARA
Direction: left-to-right
Number base: 10
Visual style: organic
Character inventory: 162 glyphs
- 26 uppercase alphabet glyphs
- 26 lowercase alphabet glyphs
- 10 numeral glyphs
- 20 punctuation glyphs
- 20 mathematical operator glyphs
- 20 logical operator glyphs
- 30 programming glyphs
- 10 control glyphs

## Canonical character identity
Each glyph has a stable NX-* ID and a project-local codepoint in U+E000..U+E0A1.
The manifest is authoritative for IDs, names, category and codepoint mapping.
SVG files are draft visual proposals; they require human design review before being frozen.

## Compatibility
Private Use Area codepoints are not globally assigned meanings by Unicode.
NEXARA applications must ship the manifest and a compatible font/renderer.
