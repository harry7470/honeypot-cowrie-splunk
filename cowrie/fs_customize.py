"""Copy Cowrie's fs.pickle: rename /home/phil to /home/deploy and match the
sizes of /etc/passwd, group and shadow to the honeyfs-custom files.

Run with Cowrie's venv as the cowrie user:
  cowrie-env/bin/python fs_customize.py src/cowrie/data/fs.pickle etc/fs-custom.pickle honeyfs-custom
Cowrie does not update listed sizes for honeyfs overrides, so without this
`ls -la /etc/passwd` and `wc -c /etc/passwd` would disagree."""
import calendar, os, pickle, sys
from cowrie.shell.fs import A_NAME, A_TYPE, A_SIZE, A_CTIME, A_CONTENTS, T_DIR

src, dst, honeyfs = sys.argv[1:4]
WHEN = calendar.timegm((2026, 11, 17, 4, 40, 0, 0, 0, 0))
with open(src, "rb") as f:
    root = pickle.load(f)

def walk(node, path):
    yield path, node
    if node[A_TYPE] == T_DIR and isinstance(node[A_CONTENTS], list):
        for c in node[A_CONTENTS]:
            yield from walk(c, path.rstrip("/") + "/" + c[A_NAME])

def get(path):
    for p, n in walk(root, "/"):
        if p == path:
            return n
    sys.exit("not found: " + path)

home = get("/home/phil")
home[A_NAME] = "deploy"
home[A_CTIME] = WHEN
for rel in ("etc/passwd", "etc/group", "etc/shadow"):
    data = open(os.path.join(honeyfs, rel), "rb").read()
    n = get("/" + rel)
    n[A_SIZE] = len(data)
    n[A_CTIME] = WHEN
    if isinstance(n[A_CONTENTS], (bytes, bytearray)):
        n[A_CONTENTS] = data
    print(f"/{rel}: size now {len(data)}")
left = [p for p, n in walk(root, "/") if "phil" in p or (isinstance(n[A_CONTENTS], (bytes, bytearray)) and b"phil" in n[A_CONTENTS])]
print("still mentioning phil:", left or "none")
with open(dst, "wb") as f:
    pickle.dump(root, f)
print("written", dst)
