#!/usr/bin/env python3
"""Build the Git companion for comparison with the installed prototype."""
import argparse
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
GIT = ROOT/'core/accelerators/git'
sys.path[:0] = [str(ROOT/'tools/debian'), str(GIT)]
from package import package
from codec import prepare

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('archive', type=Path, help='zlib-1.3.1.tar.gz')
parser.add_argument('--version', required=True)
args = parser.parse_args()
if args.archive.name != 'zlib-1.3.1.tar.gz':
    parser.error('Expected zlib-1.3.1.tar.gz')
with tempfile.TemporaryDirectory() as tmp:
    stage = Path(tmp)
    prepare(args.archive, stage)
    for name in ['compile-codecs.sh', 'launch.c']:
        shutil.copyfile(GIT/name, stage/name)
    shutil.copyfile(ROOT/'protocol/inflate.h', stage/'contract.h')
    shutil.copyfile(ROOT/'protocol/kernel-inflate.h', stage/'kernel-inflate.h')
    package(stage, Path(__file__).with_name('recipe.sh'), 'codec', args.version)
