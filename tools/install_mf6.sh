#!/bin/sh
# MODFLOW 6 from conda-forge (GitHub release downloads are blocked in the cloud environment).
# Installs to /opt/mf6env; the model code looks for MF6 in $MF6_EXE, then /opt/mf6env/bin/mf6, then PATH.
set -e
T=$(mktemp -d)
curl -sS -o "$T/mm.tar.bz2" https://conda.anaconda.org/conda-forge/linux-64/micromamba-2.10.0-0.tar.bz2
tar -xjf "$T/mm.tar.bz2" -C "$T" bin/micromamba
"$T/bin/micromamba" create -y -q -p /opt/mf6env -c conda-forge --override-channels modflow6
/opt/mf6env/bin/mf6 --version
