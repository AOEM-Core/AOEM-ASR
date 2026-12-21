"""P03I offline complexity ablations. No shader changes, datasets or device dependencies."""
import json
import math
from pathlib import Path

METHODS = ('json', 'none', 'graph', 'tie')
PENALTY = .004
TOLERANCE = .001


def _node(op, *inputs):
    # Structural identity, never evaluated in the renderer. Only symmetric ops commute.
    if op in ('+', '*', 'dot'):
        inputs = tuple(sorted(inputs))
    return (op, *inputs)


def _literal(*values):
    values = tuple(map(float, values))
    if not all(map(math.isfinite, values)):
        raise ValueError('non-finite parameter')
    return ('constant', *values)


def _direction(key, vectors):
    a, b, c, r, unit, sign = key
    if sorted((a, b, c)) != [0, 1, 2] or sign not in (-1, 1) or r == 0:
        raise ValueError('unsupported direction')
    u, v = vectors[b], vectors[c]
    if abs(r) != 1:
        v = _node('*', _literal(abs(r)), v)
    # unit(-x) = -unit(x), including at the epsilon guard.
    if r < 0:
        z = _node('-', u, v) if sign > 0 else _node('-', v, u)
    else:
        z = _node('+', u, v)
        if sign < 0:
            z = _node('neg', z)
    if unit:
        z = _node('/', z, _node('max', _node('length', z), _literal(1e-6)))
    return _node('saturate', _node('dot', vectors[a], z))


def _response(x, scale, family):
    k = _literal(scale)
    if family == 'exp':
        return _node('exp', _node('*', k, _node('-', x, _literal(1))))
    if family == 'rational':
        z = _node('*', k, _node('-', _literal(1), x))
        return _node('reciprocal', _node('+', _literal(1), z))
    if family == 'continuous':
        return _node('pow', x, k)
    if family != 'multiply' or not (1 <= scale <= 64 and int(scale) == scale):
        raise ValueError('unsupported response')

    def power(n):
        if n == 1:
            return x
        v = power(n//2)
        square = _node('*', v, v)
        return _node('*', square, x) if n % 2 else square
    return power(int(scale))


def _modulation(terms):
    # The value entering the optional field is the common post-view stage.
    curr = ('input', 'curr')
    features = {
        'yaw': ('input', 'V.x'),
        'cross': ('input', 'rot.w'),
        'stretch': _node('signed_clamp', _node('/', _node('+', ('input','y'), _literal(5)), _literal(10))),
        'height': _node('signed_clamp', _node('/', ('input','z'), _literal(12))),
        'width': _node('min', _literal(1), _node('/', _node('abs', ('input','x')), _literal(20))),
        'intensity': _node('min', _literal(2), _node('dot', curr, _literal(*([20.833333]*3))))
    }
    values = []
    bias = 1.
    for keys, coeff in terms:
        if not keys:
            bias += coeff
            continue
        keys = sorted(keys)
        product = features[keys[0]]
        for key in keys[1:]:
            product = _node('*', product, features[key])
        values.append(_node('*', product, _literal(coeff)))
    y = _literal(bias)
    for v in sorted(values):
        y = _node('+', y, v)
    return _node('*', curr, _node('field_clamp', y))


def graph(recipe):
    """Return distinct reachable operation tuples for all variable parts of the recipe."""
    nodes = set()

    def visit(t):
        if t[0] in ('constant', 'input') or t in nodes:
            return
        nodes.add(t)
        for child in t[1:]:
            visit(child)

    if not recipe['ops'] or len(recipe['weights']) != 1+len(recipe['ops']):
        raise ValueError('one RGB coefficient per lobe plus the common bias required')
    # Each shape is called for the current and fixed views on each of three lights.
    for view in ('view', 'fixed'):
        for lamp in ('key', 'fill', 'rim'):
            vectors = [('input', n) for n in ('normal', view, lamp)]
            terms = []
            for (key, p, family), rgb in zip(recipe['ops'], recipe['weights'][1:], strict=True):
                val = _response(_direction(key, vectors), p, family)
                terms.append(_node('*', val, _literal(*rgb)))
            terms.sort()
            out = terms[0]
            for t in terms[1:]:
                out = _node('+', out, t)
            visit(out)
    if recipe.get('modulation'):
        visit(_modulation(recipe['modulation']))
    return nodes


def costs(g_directory, names):
    """Historical compact recipe bytes and canonical DAG sizes. P03 is external."""
    out = {}
    for n in names:
        if n == 'p03':
            out[n] = {'json': 0, 'graph': 0}
            continue
        source = json.loads((Path(g_directory)/n/'params.json').read_text(encoding='utf8'))
        recipe = {k:source[k] for k in ('ops','weights','modulation') if k in source}
        encoded = json.dumps(recipe, sort_keys=True, separators=(',',':'), allow_nan=False)
        out[n] = {'json':len(encoded.encode()), 'graph':len(graph(recipe))}
    return out


def choose(risks, costs, method):
    """Order automatic candidates only, with deterministic tie-breaking."""
    if method not in METHODS or not risks or 'p03' in risks or not all(map(math.isfinite, risks.values())):
        raise ValueError('expected finite automatic risks and a known ranking method')
    best = min(risks.values())

    def key(n):
        r = risks[n]
        if method in ('json', 'graph'):
            return (r+PENALTY*math.log2(costs[n][method]/costs['exp'][method]), n)
        if method == 'tie' and r <= best + TOLERANCE:
            return (0, costs[n]['graph'], r, n)
        return (1, r, n)
    return sorted(risks, key=key)
