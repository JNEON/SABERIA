import argparse, ast, json
from pathlib import Path
EXCLUDED={".git",".venv","venv","__pycache__",".pytest_cache",".ruff_cache","node_modules","dist","build",".mypy_cache","inventario_documentacion"}
def main():
 p=argparse.ArgumentParser(); p.add_argument("--root",required=True); p.add_argument("--output",required=True); a=p.parse_args()
 root=Path(a.root).resolve(); result=[]
 for f in sorted(root.rglob("*.py")):
  if any(x in EXCLUDED for x in f.parts): continue
  try:
   src=f.read_text(encoding="utf-8-sig"); tree=ast.parse(src)
  except Exception as e:
   result.append({"file":str(f.relative_to(root)),"error":str(e)}); continue
  symbols=[]
  for n in ast.walk(tree):
   if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
    kind="class" if isinstance(n,ast.ClassDef) else ("async_function" if isinstance(n,ast.AsyncFunctionDef) else "function")
    symbols.append({"name":n.name,"kind":kind,"line":n.lineno,"end_line":getattr(n,"end_lineno",None),"signature":ast.unparse(n.args) if hasattr(n,"args") else "","docstring":ast.get_docstring(n) or ""})
  imports=[]
  for n in ast.walk(tree):
   if isinstance(n,ast.Import): imports += [x.name for x in n.names]
   elif isinstance(n,ast.ImportFrom): imports.append("."*n.level+(n.module or ""))
  result.append({"file":str(f.relative_to(root)),"lines":len(src.splitlines()),"imports":sorted(set(imports)),"symbols":sorted(symbols,key=lambda x:(x["line"],x["name"]))})
 out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
 print(f"Catálogo Python generado: {out}"); print(f"Módulos Python: {len(result)}")
if __name__=="__main__": main()
