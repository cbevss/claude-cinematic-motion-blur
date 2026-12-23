# Basic: plan the shutter for a shot list

Demonstrates turning shots into blur lengths and flags before rendering anything.

From the skill folder:

```bash
python scripts/shutter.py batch templates/shot-list.json
python scripts/shutter.py rotate --fps 24 --rpm 600 --blades 3 --radius-px 300
python scripts/shutter.py pan --focal 35 --degrees 90 --seconds 4
```

Expected: shot 020 needs a 180 px streak; 030 is flagged for judder; 040 exceeds its 8 px legibility limit (drop it to 45 degrees or slow the slide). The rotor reports `appears slower than it is`. The pan crosses the frame in 2.4 s and would need 11.6 s for the same arc to meet the guideline.

Status: Tested, Python 3.13.
