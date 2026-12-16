"""Turn a percent-format script (cells separated by '# %%' / '# %% [markdown]') into an .ipynb.

Usage: python scripts/build_notebook.py notebooks/src/02_segments.py notebooks/02_segments.ipynb
"""
import sys
import nbformat


def parse(path):
    cells, kind, buf = [], None, []

    def flush():
        if kind is None:
            return
        text = "\n".join(buf).strip("\n")
        if kind == "md":
            text = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in text.splitlines())
            cells.append(nbformat.v4.new_markdown_cell(text))
        elif text:
            cells.append(nbformat.v4.new_code_cell(text))

    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("# %%"):
            flush()
            kind, buf = ("md" if "[markdown]" in line else "code"), []
        else:
            buf.append(line)
    flush()
    return cells


if __name__ == "__main__":
    nb = nbformat.v4.new_notebook()
    nb.cells = parse(sys.argv[1])
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nbformat.write(nb, sys.argv[2])
