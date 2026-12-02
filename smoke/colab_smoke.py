"""Runtime smoke test of a generated Colab notebook on a plain Ubuntu runner.

Executes, in one Jupyter kernel and in order, every code cell before the first exercise
cell (`YOUR CODE HERE`): the Colab pip install, the Ollama install/serve/pull, model
selection, the Ollama reachability check and the imports. Then it runs the Colab-only
cells that import google.colab (inspect view / download logs) against a stub
`google.colab` and a dummy ./logs, so their code paths execute too.
"""
import json, pathlib, sys
import nbformat
from nbclient import NotebookClient

path = pathlib.Path(sys.argv[1])
nb = nbformat.read(path, as_version=4)
cells = [c for c in nb.cells if c.cell_type == "code" and c.source.strip()]
first_ex = next((i for i, c in enumerate(cells) if "YOUR CODE HERE" in c.source), len(cells))
setup = cells[:first_ex]
colab_only = [c for c in cells[first_ex:] if "google.colab" in c.source
              and not all(l.lstrip().startswith("#") for l in c.source.splitlines() if "google.colab" in l)]
prep = nbformat.v4.new_code_cell(
    "import os, pathlib\npathlib.Path('logs').mkdir(exist_ok=True)\n"
    "pathlib.Path('logs/dummy.eval').write_text('x')\n"
    "# stub google.colab.files: download() only checks the file exists\n"
    "import sys, types\n"
    "files = types.ModuleType('google.colab.files')\n"
    "files.download = lambda n: print('[stub] download', n, os.path.getsize(n), 'bytes')\n"
    "colab = types.ModuleType('google.colab'); colab.files = files\n"
    "sys.modules.setdefault('google', types.ModuleType('google'))\n"
    "sys.modules['google.colab'] = colab; sys.modules['google.colab.files'] = files")
run = nbformat.v4.new_notebook(metadata=nb.metadata)
run.cells = [nbformat.v4.new_code_cell(c.source) for c in setup] + [prep] + \
            [nbformat.v4.new_code_cell(c.source) for c in colab_only]
print(f"{path.name}: executing {len(setup)} setup cell(s) + {len(colab_only)} Colab-only cell(s)")
for c in run.cells:
    print("  >", c.source.splitlines()[0][:100])
client = NotebookClient(run, timeout=1800, kernel_name="python3", allow_errors=False,
                        resources={"metadata": {"path": "."}})
try:
    client.execute()
finally:
    for c in run.cells:
        for o in c.get("outputs", []):
            txt = o.get("text") or "".join(o.get("data", {}).get("text/plain", "")) or \
                  (o.get("ename", "") + ": " + o.get("evalue", ""))
            if txt:
                print("   |", str(txt).strip()[-600:].replace("\n", "\n   | "))
print(f"{path.name}: OK")
