"""Measure R3.2 Gerbers in mm. Pass the RevF-R3.2 directory as the argument."""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from zipfile import ZipFile


def flashes(layer):
    assert '%FSLAX45Y45*%' in layer and '%MOMM*%' in layer
    sizes = dict(re.findall(r'%ADD(\d+)([^*]+)\*%', layer))
    selected = None
    for line in layer.splitlines():
        if line.startswith('G54D'):
            selected = line[4:-1]
        match = re.fullmatch(r'G01X(-?\d+)Y(-?\d+)D03\*', line)
        if match:
            yield tuple(int(v) / 100000 for v in match.groups()), sizes[selected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', type=Path)
    revision = parser.parse_args().revision.resolve()
    sys.path.insert(0, str(revision / 'tools'))
    import mechanical

    edge, pth, npth, mask = mechanical.read()
    posts = sorted(h for h in npth if h[2] == .6)
    assert len(posts) == 2 and posts[0][1] == posts[1][1]
    pitch = posts[1][0] - posts[0][0]
    with ZipFile(mechanical.GERBER) as archive:
        def layer(ext):
            return archive.read(next(n for n in archive.namelist() if n.endswith(ext))).decode()
        lands = [(x, y) for (x, y), a in flashes(layer('.GTL'))
                 if a == 'R,0.3X1.14' and posts[0][0] < x < posts[1][0]
                 and 0 < y - posts[0][1] < 2]
        assert len(lands) == 8 and len({y for _, y in lands}) == 1
        center = lands[0][1] - posts[0][1]
        low, high = center - .57, center + .57
        tp = (8.5852, 27.813)
        copper, = [float(a[2:]) for xy, a in flashes(layer('.GBL')) if xy == tp]
        opening, = [w for x, y, w, h, circle in mask if (x, y) == tp and circle]
        assert all(h[:2] != tp for h in pth + npth)
    sw_slots = sorted(h for h in pth if h[2] == 1 and h[3] > h[2])
    assert len(sw_slots) == 2
    width, length = sw_slots[0][2:]
    # Centered rectangular tab inside an obround. Use the largest drawing dimensions.
    clearance = width / 2 - math.hypot(.60/2, max(0, 1.40/2 - (length-width)/2))
    print(json.dumps({
        'gerber_sha256': hashlib.sha256(mechanical.GERBER.read_bytes()).hexdigest(),
        'j1_post_pitch': pitch, 'j1_post_to_edge': posts[0][1] - edge,
        'j1_centered_post_radial_clearance_nominal': (.6-.5-abs(pitch-5.78))/2,
        'j1_inner_lands_low_high': [low, high],
        'j1_overlap_with_recommended_land': min(high, 1.64) - max(low, .50),
        'sw1_slots': sw_slots, 'sw1_max_tab_to_nominal_slot_centered': clearance,
        'sw1_max_lead_diagonal': math.hypot(.70, .50),
        'sw1_body_to_right_edge_nominal': 50-(sw_slots[1][0]+sw_slots[0][0])/2-8.6/2,
        'tp8_copper_diameter': copper, 'tp8_mask_diameter': opening,
        'tp8_max_center_offset_for_1mm_flat_contact': (min(copper, opening)-1)/2,
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    main()
