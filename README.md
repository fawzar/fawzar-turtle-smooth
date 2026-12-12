# Fawzar Turtle Smooth

A forward-leaning techno display typeface for **Latin and Tamil**, built from octagonal shapes with softened corners.

- Latin: the Google Fonts Latin Core character set, with kerning and mark positioning
- Tamil: the full Unicode Tamil block, with complete shaping (vowel signs, கு/கூ forms, டி/டீ, க்ஷ, ஸ்ரீ, numerals, ₹)

![Specimen](documentation/specimen.png)

## Building

```
pip install -r requirements.txt
./build.sh
```

1. The Latin is compiled from `sources/FawzarTurtleSmooth.glyphs`.
2. `scripts/tamil.py` rebuilds the Tamil from `sources/NotoSansTamil-Bold.ttf` in the Fawzar Turtle Smooth construction:
   it scales the letters to the Latin x-height, adds weight to the horizontals, redraws curves as straight and 45° edges,
   softens the corners and applies the 20.3° slant. It keeps Noto's OpenType shaping, adjusts the shaping positions to match,
   and merges the result into the font.

`scripts/build.py` documents how the Latin was first produced from the original traced BoldItalic file.

## License and credits

This Font Software is licensed under the SIL Open Font License, Version 1.1. See [OFL.txt](OFL.txt).
The license is also available with a FAQ at https://openfontlicense.org

The Tamil letter structure and shaping are derived from Noto Sans Tamil,
Copyright 2022 The Noto Project Authors (https://github.com/notofonts/tamil), SIL Open Font License 1.1.
