"""Comprobador de nombres sin definir, sin instalar nada (solo `ast`): cazaría un `import` perdido al mover código entre módulos o un `modulo.nombre`
que ya no existe donde se esperaba. Hace dos comprobaciones sobre los módulos de la raíz:

  1. un nombre que se LEE y no es de ningún ámbito visible (local, función que lo envuelve, módulo, `builtins`);
  2. `modulo.nombre` donde `modulo` es otro módulo de la raíz importado con `import x` y `x` no define `nombre` (ni nadie lo asigna desde fuera);
     también `hasattr(modulo, "nombre")` y `getattr(modulo, "nombre")`, que fallan en silencio cuando el nombre se muda a otro módulo;
     y `from modulo import nombre`, esté donde esté: dentro de una función y bajo un `try`, el fallo tampoco se ve.

Es una aproximación honrada, no un linter completo: no mira `exec` ni `from x import *`. Uso:  python herramientas/nombres.py
"""
import ast
import builtins
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILTINS = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__spec__", "__path__", "__builtins__", "__class__"}


def _targets(node, out):
    """Nombres que liga un destino de asignación."""
    if isinstance(node, ast.Name):
        out.add(node.id)
    elif isinstance(node, (ast.Tuple, ast.List)):
        for e in node.elts:
            _targets(e, out)
    elif isinstance(node, ast.Starred):
        _targets(node.value, out)


def _binds(body_nodes, out, into_defs=False):
    """Nombres ligados en este ámbito (sin entrar en funciones, clases ni lambdas anidadas, salvo su propio nombre)."""
    stack = list(body_nodes)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
            continue
        if isinstance(n, ast.Lambda):
            continue
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                out.add((a.asname or a.name).split(".")[0])
        elif isinstance(n, (ast.Assign,)):
            for t in n.targets:
                _targets(t, out)
        elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
            _targets(n.target, out)
        elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
            _targets(n.target, out)
        elif isinstance(n, ast.NamedExpr):
            _targets(n.target, out)
        elif isinstance(n, (ast.With, ast.AsyncWith)):
            for it in n.items:
                if it.optional_vars is not None:
                    _targets(it.optional_vars, out)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            out.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            out.update(n.names)
        elif isinstance(n, ast.Delete):
            pass
        elif hasattr(ast, "MatchAs") and isinstance(n, ast.MatchAs) and n.name:
            out.add(n.name)
        elif hasattr(ast, "MatchStar") and isinstance(n, ast.MatchStar) and n.name:
            out.add(n.name)
        elif hasattr(ast, "MatchMapping") and isinstance(n, ast.MatchMapping) and n.rest:
            out.add(n.rest)
        stack.extend(ast.iter_child_nodes(n))


def _args(a):
    names = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs}
    if a.vararg:
        names.add(a.vararg.arg)
    if a.kwarg:
        names.add(a.kwarg.arg)
    return names


class _Check(ast.NodeVisitor):
    def __init__(self, modname, glob_names, problems):
        self.mod, self.problems = modname, problems
        self.scopes = [glob_names]
        self.clases = set()   # posiciones de `scopes` que son cuerpo de clase: solo se ven desde ese mismo cuerpo, no desde sus métodos

    def _loads(self, nodes, extra=()):
        for n in nodes:
            self.visit(n)

    def _function(self, node):
        for d in node.decorator_list:
            self.visit(d)
        a = node.args
        for d in a.defaults + [x for x in a.kw_defaults if x is not None]:
            self.visit(d)
        local = _args(a)
        body = node.body if not isinstance(node, ast.Lambda) else [node.body]
        _binds(body, local)
        self.scopes.append(local)
        for n in body:
            self.visit(n)
        self.scopes.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = _function

    def visit_Lambda(self, node):
        for d in node.args.defaults + [x for x in node.args.kw_defaults if x is not None]:
            self.visit(d)
        self.scopes.append(_args(node.args))
        self.visit(node.body)
        self.scopes.pop()

    def visit_ClassDef(self, node):
        for d in node.decorator_list + node.bases + [k.value for k in node.keywords]:
            self.visit(d)
        local = set()
        _binds(node.body, local)
        self.scopes.append(local)
        self.clases.add(len(self.scopes) - 1)
        for n in node.body:
            self.visit(n)
        self.clases.discard(len(self.scopes) - 1)
        self.scopes.pop()

    def _comp(self, node):
        local = set()
        for g in node.generators:
            _targets(g.target, local)
        # el primer iterable se evalúa fuera; el resto, dentro: con tolerar todo dentro basta
        self.scopes.append(local)
        for g in node.generators:
            self.visit(g.iter)
            for c in g.ifs:
                self.visit(c)
        for f in ("elt", "key", "value"):
            if hasattr(node, f):
                self.visit(getattr(node, f))
        self.scopes.pop()

    visit_ListComp = visit_SetComp = visit_GeneratorExp = visit_DictComp = _comp

    def _visible(self, name):
        ultimo = len(self.scopes) - 1
        return any(name in s for i, s in enumerate(self.scopes) if i not in self.clases or i == ultimo)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load) and node.id not in BUILTINS and not self._visible(node.id):
            self.problems.append((self.mod, node.lineno, f"nombre sin definir: {node.id}"))


def _module_names(tree):
    names = set()
    _binds(tree.body, names)
    return names


def revisar(root=ROOT):
    """Lista de (módulo, línea, mensaje)."""
    files = sorted(glob.glob(os.path.join(root, "*.py")))
    trees, top = {}, {}
    for f in files:
        mod = os.path.splitext(os.path.basename(f))[0]
        with open(f, encoding="utf-8") as fh:
            trees[mod] = ast.parse(fh.read(), f)
        top[mod] = _module_names(trees[mod])
    # atributos que otros módulos asignan desde fuera (`core.DEMO_MODE = True`)
    externos, aliases = {}, {}
    for mod, tree in trees.items():
        aliases[mod] = alias = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in top and "." not in a.name:
                        alias[a.asname or a.name] = a.name
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and n.value.id in alias:
                externos.setdefault(alias[n.value.id], set()).add(n.attr)
    problems = []
    for mod, tree in trees.items():
        _Check(mod, top[mod], problems).visit(tree)
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and not n.level and n.module in top:
                for a in n.names:
                    if a.name != "*" and a.name not in top[n.module] and a.name not in externos.get(n.module, ()):
                        problems.append((mod, n.lineno, f"{n.module} no define «{a.name}»"))
        # modulo.nombre, hasattr(modulo, "nombre") y getattr(modulo, "nombre")
        alias = aliases[mod]
        for n in ast.walk(tree):
            pedido = _pedido(n)
            if pedido and alias.get(pedido[0]) and pedido[0] not in _shadowed(tree, pedido[0]):
                target, attr = alias[pedido[0]], pedido[1]
                if attr not in top[target] and attr not in externos.get(target, ()) and not attr.startswith("__"):
                    problems.append((mod, n.lineno, f"{target} no define «{attr}»"))
    return sorted(set(problems))


def _pedido(n):
    """(nombre del módulo, atributo) si el nodo lee un atributo de un módulo, escrito como sea."""
    if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and isinstance(n.value, ast.Name):
        return n.value.id, n.attr
    if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("getattr", "hasattr") and len(n.args) >= 2
            and isinstance(n.args[0], ast.Name) and isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)):
        return n.args[0].id, n.args[1].value
    return None


def _shadowed(tree, name):
    """Si el nombre del módulo se reasigna en el archivo (p. ej. un parámetro `core`), no se comprueba."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and name in _args(n.args):
            return {name}
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id == name:
            return {name}
    return out


if __name__ == "__main__":
    ps = revisar()
    for m, ln, msg in ps:
        print(f"{m}.py:{ln}: {msg}")
    print(f"{len(ps)} problemas" if ps else "sin problemas")
    sys.exit(1 if ps else 0)
