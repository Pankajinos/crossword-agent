import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config_manager as cm

tmp = Path(tempfile.mkdtemp())
shutil.copy(cm.CONFIG_DIR / "v1.json", tmp / "v1.json")
cm.CONFIG_DIR, cm.LOG_PATH = tmp, tmp / "log.json"

v1 = cm.load(1)
assert cm.best_config() is None
assert cm.record_score(1, 2).status == "best"

v2 = cm.create_child(v1, {"hint_difficulty": 3}, "harder clues")
assert (v2.version, v2.parent_version) == (2, 1)
assert cm.record_score(2, 4).status == "reverted"
assert cm.best_config().version == 1

v3 = cm.create_child(cm.best_config(), {"word_rarity": 3}, "rarer words")
assert (v3.version, v3.parent_version) == (3, 1)

bad = {"sports": 3, "entertainment": 3, "current_affairs": 3, "other": 0}
try:
    cm.create_child(v1, {"topic_quotas": bad}, "bad")
    raise AssertionError("bad quotas were accepted")
except ValueError:
    pass

cm.append_log({"round": 1, "config_version": 1})
cm.append_log({"round": 2, "config_version": 2})
assert len(json.loads(cm.LOG_PATH.read_text())) == 2
print("PASS")
