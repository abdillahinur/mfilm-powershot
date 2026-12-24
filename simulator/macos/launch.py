"""Launch the original film OS on a persistent, project-local simulator card."""
import os
from pathlib import Path

root = Path(__file__).resolve().parents[2]
card = root / 'build/simulator/card'
frames = card / 'display/frames'
frames.mkdir(parents=True, exist_ok=True)
scene = card / 'launch.scene'
scene.write_text('open home\n')
assets = root / 'build/reference/ml-dev/filmos/sim/out'
os.chdir(card)
os.environ.update(FOS_CARD='./', MF_STATE='.', FOS_FONT=str(assets/'FOSFONT.BIN'),
                  FOS_FILMS=str(assets/'FOSFILMS.BIN'))
os.execv(root/'build/host/simulator', ['simulator', str(scene), str(frames)])
