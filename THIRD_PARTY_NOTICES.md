# Third-Party Notices

## Ultralytics YOLO

This project uses Ultralytics software and model assets in Docker build/runtime flows.

- Upstream project: https://github.com/ultralytics/ultralytics
- Legal page: https://www.ultralytics.com/legal/agpl-3-0-software-license
- License: GNU Affero General Public License v3.0 (AGPL-3.0)

### Where it is used in this repository

- `Step*/**/Dockerfile` files download YOLO model assets.
- `Step*/**/app/environment.py` modules import and initialize YOLO runtime components.

### Compliance notes

- Source code of this repository is provided for redistribution/modification workflows.
- If you deploy modified network-facing versions, AGPL may require offering corresponding source to users interacting with that deployment.
- If your usage model is incompatible with AGPL obligations, obtain an appropriate commercial license from Ultralytics.
