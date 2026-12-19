"""Assemble one complete, offline skill from the checked out repositories."""
import argparse
from pathlib import Path
from shutil import copytree
from subprocess import check_output

ROOT = Path(__file__).resolve().parents[1]
NAME = 'huawei-tech-ppt'


def tracked_copy(src, dest):
    # Only copy tracked files. Local feedback, test outputs and caches stay out.
    names = check_output(['git', '-C', str(src), 'ls-files', '-z', '--', '.']).decode('utf-8').split('\0')
    paths = {Path(n) for n in names if n}
    if Path('SKILL.md') not in paths:
        raise ValueError(f'缺少技能入口 {src}')
    def ignore(folder, entries):
        base = Path(folder).relative_to(src)
        return [n for n in entries if not any(base/n == p or base/n in p.parents for p in paths)]
    copytree(src, dest, ignore=ignore)


def install(dest):
    if dest.exists():
        raise FileExistsError(f'保留已有目录 {dest}。请指定新的 --dest 目录。')
    upstream = ROOT / 'tools/huawei-html-ppt/skills/huawei-html-ppt'
    if not (upstream/'scripts/ppt.py').is_file():
        raise ValueError('请先在仓库根目录运行 git submodule update --init tools/huawei-html-ppt')
    tracked_copy(ROOT / 'skills' / NAME, dest)
    tracked_copy(upstream, dest/'core')
    # Keep upstream's instructions next to their relative references without
    # registering a second, competing skill.
    (dest/'core/SKILL.md').rename(dest/'core/UPSTREAM.md')
    print(dest)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--dest', type=Path, default=Path.home()/'.codex/skills'/NAME,
                     help='新技能目录，包含末级目录 huawei-tech-ppt')
    try:
        install(cli.parse_args().dest.expanduser().resolve())
    except (OSError, ValueError) as exc:
        cli.error(str(exc))
