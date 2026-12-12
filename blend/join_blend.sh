#!/usr/bin/env bash
# Reassemble the saved Blender scene from its upload parts.
cd "$(dirname "$0")" && cat noema.blend.part_* > ../noema.blend && sha256sum ../noema.blend && echo 'noema.blend restored next to README.md'
