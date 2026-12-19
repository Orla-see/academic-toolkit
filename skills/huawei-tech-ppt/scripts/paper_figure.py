"""Render an original PDF region without reconstructing its contents."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess


def extract(pdf, page, box, dest, dpi=216, renderer=None):
    """box is left, top, right, bottom in displayed PDF points (72 dpi)."""
    exe = renderer or shutil.which('pdftoppm')
    if not exe:
        raise RuntimeError('Install Poppler or pass --renderer /path/to/pdftoppm')
    pdf, dest = Path(pdf).resolve(), Path(dest).resolve()
    l, t, r, b = [round(v * dpi / 72) for v in box]
    if page < 1 or dpi < 72 or min(l,t) < 0 or r <= l or b <= t or dest.suffix.lower() != '.png':
        raise ValueError('Expected a 1-based page, positive crop, dpi >=72 and .png output')
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(exe), '-f', str(page), '-l', str(page), '-singlefile',
                    '-r', str(dpi), '-x', str(l), '-y', str(t), '-W', str(r-l),
                    '-H', str(b-t), '-png', str(pdf), str(dest)[:-4]], check=True)
    if not dest.is_file():
        raise RuntimeError('No PNG produced. Check page number and bounds.')
    return dict(page=page, box_pt=box, dpi=dpi, image=dest.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf')
    parser.add_argument('page', type=int)
    parser.add_argument('output')
    parser.add_argument('--box', nargs=4, type=float, required=True, metavar=('L','T','R','B'))
    parser.add_argument('--dpi', type=int, default=216)
    parser.add_argument('--renderer')
    a = parser.parse_args()
    print(json.dumps(extract(a.pdf, a.page, a.box, a.output, a.dpi, a.renderer)))
